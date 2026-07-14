"""Content CRUD business rules (FR-CONT-1…7)."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import BinaryIO

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError, ConflictError, ForbiddenError, NotFoundError
from app.models import (
    BrandMember,
    ContentAssignee,
    ContentItem,
    MediaAttachment,
    User,
)
from app.models.content import MAX_ATTACHMENT_BYTES
from app.models.enums import BrandRole, ContentStatus, ContentType
from app.schemas.content import (
    AssigneeResponse,
    AttachmentResponse,
    ContentCreateRequest,
    ContentDetailResponse,
    ContentListResponse,
    ContentSummaryResponse,
    ContentUpdateRequest,
    _validate_trend_expiry,
)
from app.services import activity, priority, state_machine
from app.services.storage import (
    ALLOWED_IMAGE_TYPES,
    StoragePort,
    build_storage_key,
    signed_media_url,
)

# States in which the content body may change (FR-CONT-2).
EDITABLE_STATUSES = {ContentStatus.DRAFT.value, ContentStatus.REVISION_REQUESTED.value}


class UnsupportedMediaError(AppError):
    status_code = 415
    code = "unsupported_media_type"


class PayloadTooLargeError(AppError):
    status_code = 413
    code = "payload_too_large"


def _now() -> datetime:
    return datetime.now(UTC)


def can_edit(content: ContentItem, membership: BrandMember) -> bool:
    if content.status not in EDITABLE_STATUSES:
        return False
    is_author = content.created_by == membership.user_id
    is_manager = membership.role in (BrandRole.MANAGER.value, BrandRole.ADMIN.value)
    return is_author or is_manager


def can_delete(content: ContentItem, membership: BrandMember) -> bool:
    if membership.role == BrandRole.ADMIN.value:
        return content.status != ContentStatus.PUBLISHED.value
    return (
        content.created_by == membership.user_id
        and content.status == ContentStatus.DRAFT.value
    )


def _require(condition: bool, error: AppError) -> None:
    if not condition:
        raise error


# ---------------------------------------------------------------- responses

def _assignees_map(
    db: Session, content_ids: list[uuid.UUID]
) -> dict[uuid.UUID, list[AssigneeResponse]]:
    if not content_ids:
        return {}
    rows = db.execute(
        select(ContentAssignee.content_id, User.id, User.name)
        .join(User, User.id == ContentAssignee.user_id)
        .where(ContentAssignee.content_id.in_(content_ids))
    ).all()
    result: dict[uuid.UUID, list[AssigneeResponse]] = {}
    for content_id, user_id, name in rows:
        result.setdefault(content_id, []).append(AssigneeResponse(user_id=user_id, name=name))
    return result


def to_summaries(
    db: Session, contents: list[ContentItem], now: datetime | None = None
) -> list[ContentSummaryResponse]:
    """Batch-build list rows for a set of content items (author + assignees +
    priority/escalation), reused by the dashboard and analytics."""
    if not contents:
        return []
    now = now or _now()
    author_ids = {content.created_by for content in contents}
    authors = {
        user.id: user.name
        for user in db.scalars(select(User).where(User.id.in_(author_ids)))
    }
    assignees = _assignees_map(db, [content.id for content in contents])
    return [
        _summary(content, authors.get(content.created_by, "Unknown"),
                 assignees.get(content.id, []), now)
        for content in contents
    ]


def _summary(
    content: ContentItem,
    author_name: str,
    assignees: list[AssigneeResponse],
    now: datetime,
) -> ContentSummaryResponse:
    return ContentSummaryResponse(
        id=content.id,
        title=content.title,
        content_type=ContentType(content.content_type),
        status=ContentStatus(content.status),
        channel=content.channel,
        expiry_at=content.expiry_at,
        updated_at=content.updated_at,
        created_at=content.created_at,
        author_name=author_name,
        assignees=assignees,
        priority_score=priority.priority_score(content.content_type, content.expiry_at, now),
        is_escalated=priority.is_escalated(
            content.content_type, content.status, content.expiry_at, now
        ),
        is_expired=priority.is_expired(content.content_type, content.expiry_at, now),
    )


def to_detail(db: Session, content: ContentItem, membership: BrandMember) -> ContentDetailResponse:
    author = db.get(User, content.created_by)
    assignees = _assignees_map(db, [content.id]).get(content.id, [])
    attachments = db.scalars(
        select(MediaAttachment)
        .where(MediaAttachment.content_id == content.id)
        .order_by(MediaAttachment.created_at)
    ).all()
    summary = _summary(content, author.name if author else "Unknown", assignees, _now())
    return ContentDetailResponse(
        **summary.model_dump(),
        body=content.body,
        scheduled_for=content.scheduled_for,
        published_at=content.published_at,
        created_by=content.created_by,
        attachments=[
            AttachmentResponse(
                id=item.id,
                file_name=item.file_name,
                mime_type=item.mime_type,
                size_bytes=item.size_bytes,
                url=signed_media_url(item.id),
                created_at=item.created_at,
            )
            for item in attachments
        ],
        can_edit=can_edit(content, membership),
        can_delete=can_delete(content, membership),
        available_transitions=[
            ContentStatus(target)
            for target in state_machine.available_targets(
                content.status,
                membership.role,
                is_author=content.created_by == membership.user_id,
            )
        ],
    )


# ---------------------------------------------------------------- CRUD

def create_content(
    db: Session, brand_id: uuid.UUID, author: User, data: ContentCreateRequest
) -> ContentItem:
    content = ContentItem(
        brand_id=brand_id,
        title=data.title,
        body=data.body,
        content_type=data.content_type.value,
        channel=data.channel,
        expiry_at=data.expiry_at,
        created_by=author.id,
    )
    db.add(content)
    db.flush()
    activity.record(
        db,
        brand_id=brand_id,
        actor_id=author.id,
        action="content.created",
        entity_type="content",
        entity_id=content.id,
        metadata={"title": content.title, "type": content.content_type},
    )
    return content


def update_content(
    db: Session, content: ContentItem, membership: BrandMember, data: ContentUpdateRequest
) -> ContentItem:
    _require(
        content.status in EDITABLE_STATUSES,
        ConflictError("Content can only be edited in draft or revision-requested state"),
    )
    _require(
        can_edit(content, membership),
        ForbiddenError("Only the author or a manager can edit this content"),
    )

    changes = data.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(content, field, value.value if field == "content_type" else value)

    # The trend invariant must hold after any combination of changes.
    # (Pydantic can't cross-validate partial updates against current state.)
    try:
        _validate_trend_expiry(content.content_type, content.expiry_at)
    except ValueError as exc:
        raise AppError(str(exc)) from exc

    if changes:
        activity.record(
            db,
            brand_id=content.brand_id,
            actor_id=membership.user_id,
            action="content.updated",
            entity_type="content",
            entity_id=content.id,
            metadata={"fields": sorted(changes.keys())},
        )
    db.flush()
    return content


def soft_delete(db: Session, content: ContentItem, membership: BrandMember) -> None:
    _require(
        can_delete(content, membership),
        ForbiddenError("You cannot delete this content"),
    )
    content.deleted_at = _now()
    activity.record(
        db,
        brand_id=content.brand_id,
        actor_id=membership.user_id,
        action="content.deleted",
        entity_type="content",
        entity_id=content.id,
        metadata={"title": content.title},
    )


def set_assignees(
    db: Session, content: ContentItem, membership: BrandMember, user_ids: list[uuid.UUID]
) -> None:
    _require(
        can_edit(content, membership) or membership.role != BrandRole.CREATOR.value,
        ForbiddenError("Only the author or a manager can assign this content"),
    )
    # Every assignee must be a member of the brand.
    member_ids = set(
        db.scalars(
            select(BrandMember.user_id).where(BrandMember.brand_id == content.brand_id)
        ).all()
    )
    unknown = [str(uid) for uid in user_ids if uid not in member_ids]
    _require(not unknown, ConflictError(f"Not brand members: {', '.join(unknown)}"))

    existing = db.scalars(
        select(ContentAssignee).where(ContentAssignee.content_id == content.id)
    ).all()
    wanted = set(user_ids)
    for row in existing:
        if row.user_id not in wanted:
            db.delete(row)
    current = {row.user_id for row in existing}
    for user_id in wanted - current:
        db.add(
            ContentAssignee(
                content_id=content.id, user_id=user_id, assigned_by=membership.user_id
            )
        )
    activity.record(
        db,
        brand_id=content.brand_id,
        actor_id=membership.user_id,
        action="content.assignees_changed",
        entity_type="content",
        entity_id=content.id,
        metadata={"assignees": [str(uid) for uid in user_ids]},
    )
    db.flush()


# ---------------------------------------------------------------- attachments

def add_attachment(
    db: Session,
    storage: StoragePort,
    content: ContentItem,
    membership: BrandMember,
    *,
    file_name: str,
    mime_type: str,
    size_bytes: int,
    stream: BinaryIO,
) -> MediaAttachment:
    _require(
        can_edit(content, membership),
        ForbiddenError("Only the author or a manager can attach media"),
    )
    if mime_type not in ALLOWED_IMAGE_TYPES:
        raise UnsupportedMediaError("Only jpg, png, webp, and gif images are allowed")
    if size_bytes > MAX_ATTACHMENT_BYTES:
        raise PayloadTooLargeError("Attachments are limited to 10 MB")

    key = build_storage_key(content.brand_id, mime_type)
    storage.save(key, stream)
    attachment = MediaAttachment(
        content_id=content.id,
        storage_path=key,
        file_name=file_name[:255],
        mime_type=mime_type,
        size_bytes=size_bytes,
        uploaded_by=membership.user_id,
    )
    db.add(attachment)
    db.flush()
    activity.record(
        db,
        brand_id=content.brand_id,
        actor_id=membership.user_id,
        action="attachment.added",
        entity_type="attachment",
        entity_id=attachment.id,
        metadata={"file_name": attachment.file_name},
    )
    return attachment


def remove_attachment(
    db: Session,
    storage: StoragePort,
    content: ContentItem,
    membership: BrandMember,
    attachment_id: uuid.UUID,
) -> None:
    attachment = db.get(MediaAttachment, attachment_id)
    if attachment is None or attachment.content_id != content.id:
        raise NotFoundError("Attachment not found")
    _require(
        can_edit(content, membership),
        ForbiddenError("Only the author or a manager can remove media"),
    )
    storage.delete(attachment.storage_path)
    db.delete(attachment)
    activity.record(
        db,
        brand_id=content.brand_id,
        actor_id=membership.user_id,
        action="attachment.removed",
        entity_type="attachment",
        entity_id=attachment_id,
    )


# ---------------------------------------------------------------- listing

DEFAULT_SORT = "priority"

_TYPE_WEIGHT_EXPR = case(
    (ContentItem.content_type == ContentType.TREND.value, priority.TYPE_WEIGHTS["trend"]),
    (ContentItem.content_type == ContentType.CAMPAIGN.value, priority.TYPE_WEIGHTS["campaign"]),
    else_=priority.TYPE_WEIGHTS["evergreen"],
)


def _hours_to_expiry_expr(dialect_name: str, now: datetime):
    """Portable (expiry_at - now) in hours — SQLite julianday vs Postgres epoch."""
    if dialect_name == "sqlite":
        return (func.julianday(ContentItem.expiry_at) - func.julianday(now)) * 24.0
    return func.extract("epoch", ContentItem.expiry_at - now) / 3600.0


def _priority_order(dialect_name: str, now: datetime):
    """SQL mirror of priority.priority_score for correct paginated sorting.

    Kept in lockstep with the pure module by test_priority_sort_matches_scores.
    """
    hours = _hours_to_expiry_expr(dialect_name, now)
    urgency = case(
        (ContentItem.expiry_at.is_(None), 0.0),
        (hours >= priority.URGENCY_WINDOW_HOURS, 0.0),
        (hours <= 0, float(priority.MAX_URGENCY)),
        else_=priority.MAX_URGENCY * (priority.URGENCY_WINDOW_HOURS - hours)
        / priority.URGENCY_WINDOW_HOURS,
    )
    return _TYPE_WEIGHT_EXPR + urgency


def _order_by(sort: str, dialect_name: str, now: datetime):
    if sort == "updated":
        return (ContentItem.updated_at.desc(),)
    if sort == "created":
        return (ContentItem.created_at.desc(),)
    if sort == "expiry":
        return (
            case((ContentItem.expiry_at.is_(None), 1), else_=0),
            ContentItem.expiry_at.asc(),
        )
    # priority (default): highest score first, deadline as tiebreak.
    return (
        _priority_order(dialect_name, now).desc(),
        case((ContentItem.expiry_at.is_(None), 1), else_=0),
        ContentItem.expiry_at.asc(),
        ContentItem.updated_at.desc(),
    )


def _expired_condition(now: datetime):
    """Trend items past expiry and not yet published (FR-TREND-5)."""
    return (
        (ContentItem.content_type == ContentType.TREND.value)
        & (ContentItem.expiry_at < now)
        & (ContentItem.status != ContentStatus.PUBLISHED.value)
    )


def list_content(
    db: Session,
    brand_id: uuid.UUID,
    *,
    status: ContentStatus | None,
    content_type: ContentType | None,
    assignee_id: uuid.UUID | None,
    sort: str,
    include_expired: bool,
    limit: int,
    offset: int,
) -> ContentListResponse:
    now = _now()
    dialect_name = db.get_bind().dialect.name

    conditions = [ContentItem.brand_id == brand_id, ContentItem.deleted_at.is_(None)]
    if status is not None:
        conditions.append(ContentItem.status == status.value)
    if content_type is not None:
        conditions.append(ContentItem.content_type == content_type.value)
    if assignee_id is not None:
        conditions.append(
            ContentItem.id.in_(
                select(ContentAssignee.content_id).where(ContentAssignee.user_id == assignee_id)
            )
        )
    # Expired trend content drops out of active queues unless asked for.
    if not include_expired:
        conditions.append(~_expired_condition(now))

    total = db.scalar(select(func.count()).select_from(ContentItem).where(*conditions)) or 0

    rows = db.execute(
        select(ContentItem, User.name)
        .join(User, User.id == ContentItem.created_by)
        .where(*conditions)
        .order_by(*_order_by(sort, dialect_name, now))
        .limit(limit)
        .offset(offset)
    ).all()

    assignees = _assignees_map(db, [content.id for content, _ in rows])
    return ContentListResponse(
        items=[
            _summary(content, author_name, assignees.get(content.id, []), now)
            for content, author_name in rows
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


def list_escalations(db: Session, brand_id: uuid.UUID) -> list[ContentSummaryResponse]:
    """Trend content in draft/review within 24h of expiry (FR-TREND-4),
    priority-ordered — the dashboard alert panel's data source."""
    now = _now()
    dialect_name = db.get_bind().dialect.name
    window_end = now + timedelta(hours=priority.ESCALATION_HOURS)

    rows = db.execute(
        select(ContentItem, User.name)
        .join(User, User.id == ContentItem.created_by)
        .where(
            ContentItem.brand_id == brand_id,
            ContentItem.deleted_at.is_(None),
            ContentItem.content_type == ContentType.TREND.value,
            ContentItem.status.in_(
                [ContentStatus.DRAFT.value, ContentStatus.IN_REVIEW.value]
            ),
            ContentItem.expiry_at.is_not(None),
            ContentItem.expiry_at <= window_end,
        )
        .order_by(*_order_by("priority", dialect_name, now))
    ).all()

    assignees = _assignees_map(db, [content.id for content, _ in rows])
    return [
        _summary(content, author_name, assignees.get(content.id, []), now)
        for content, author_name in rows
    ]
