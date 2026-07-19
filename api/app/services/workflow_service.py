"""Approval workflow effects (FR-APPR-1…8): transitions, versions, history,
comments. Every status change writes its approval event and activity-log row
in the same transaction as the update (ADR-7) — the analytics spine."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.errors import AppError, ConflictError, ForbiddenError, NotFoundError
from app.models import (
    ApprovalEvent,
    BrandMember,
    Comment,
    ContentItem,
    ContentVersion,
    MediaAttachment,
    User,
)
from app.models.enums import ContentStatus, ContentType
from app.schemas.workflow import (
    ApprovalEventResponse,
    CommentResponse,
    TransitionRequest,
    VersionDetailResponse,
    VersionSummaryResponse,
)
from app.services import activity, ai_review, priority, state_machine


def _now() -> datetime:
    return datetime.now(UTC)


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


# ---------------------------------------------------------------- transitions

def _validate_submit(content: ContentItem) -> None:
    """FR-APPR-3: submission needs real content, and live trend windows."""
    if not content.title.strip() or not content.body.strip():
        raise AppError("Add a title and body before submitting for review")
    is_trend = content.content_type == ContentType.TREND.value
    if is_trend and (content.expiry_at is None or _as_utc(content.expiry_at) <= _now()):
        raise AppError("Trend content needs a future expiry before submission")


def _snapshot(db: Session, content: ContentItem, actor_id: uuid.UUID) -> ContentVersion:
    """Immutable version capture on each submission (FR-APPR-7)."""
    next_number = (
        db.scalar(
            select(func.coalesce(func.max(ContentVersion.version_number), 0)).where(
                ContentVersion.content_id == content.id
            )
        )
        + 1
    )
    attachments = db.scalars(
        select(MediaAttachment).where(MediaAttachment.content_id == content.id)
    ).all()
    version = ContentVersion(
        content_id=content.id,
        version_number=next_number,
        title=content.title,
        body=content.body,
        attachments_manifest=[
            {
                "id": str(item.id),
                "file_name": item.file_name,
                "mime_type": item.mime_type,
                "size_bytes": item.size_bytes,
            }
            for item in attachments
        ],
        created_by=actor_id,
    )
    db.add(version)
    db.flush()
    return version


def _maybe_log_escalation(db: Session, content: ContentItem, actor_id: uuid.UUID) -> None:
    """Record an escalation when trend content is submitted already inside the
    24h window (FR-TREND-4). Items that *drift* into the window while sitting
    are surfaced live in the UI and logged by the M12 scheduler (the same
    place email escalation lands, per assumption A14)."""
    if priority.is_escalated(
        content.content_type, ContentStatus.IN_REVIEW.value, content.expiry_at, _now()
    ):
        activity.record(
            db,
            brand_id=content.brand_id,
            actor_id=actor_id,
            action="content.escalated",
            entity_type="content",
            entity_id=content.id,
            metadata={"expiry_at": content.expiry_at.isoformat() if content.expiry_at else None},
        )


def perform_transition(
    db: Session, content: ContentItem, membership: BrandMember, data: TransitionRequest
) -> ContentItem:
    from_status = content.status
    to_status = data.to_status.value

    rule = state_machine.rule_for(from_status, to_status)
    if rule is None:
        raise ConflictError(
            f"Content cannot move from {from_status} to {to_status}"
        )

    is_author = content.created_by == membership.user_id
    if not state_machine.is_permitted(rule, membership.role, is_author=is_author):
        raise ForbiddenError("You are not allowed to perform this action")

    note = (data.note or "").strip() or None
    if rule.requires_note and note is None:
        raise AppError("A note explaining the decision is required")

    # Compare-and-swap on the status column: two reviewers acting on the same
    # item at once must not both "win" (e.g. approve + reject, or a duplicated
    # approval event). Whoever loses the race gets a 409 and a fresh view.
    claimed = db.execute(
        update(ContentItem)
        .where(ContentItem.id == content.id, ContentItem.status == from_status)
        .values(status=to_status)
    ).rowcount
    if claimed == 0:
        db.expire(content)
        raise ConflictError(
            "This content was just updated by someone else — refresh and try again"
        )
    content.status = to_status  # keep the ORM instance in sync with the UPDATE

    # Target-specific requirements and effects.
    if to_status == ContentStatus.IN_REVIEW.value:
        _validate_submit(content)
        version = _snapshot(db, content, membership.user_id)
        _maybe_log_escalation(db, content, membership.user_id)
        # Advisory AI review (FR-AI-1) — never blocks; run_review swallows all
        # provider errors so a failure here cannot roll back the transition.
        ai_review.run_review(db, content.brand_id, version)
    elif to_status == ContentStatus.SCHEDULED.value:
        if data.scheduled_for is None or _as_utc(data.scheduled_for) <= _now():
            raise AppError("Scheduling requires a future date and time")
        content.scheduled_for = data.scheduled_for
    elif to_status == ContentStatus.PUBLISHED.value:
        content.published_at = _now()

    db.add(
        ApprovalEvent(
            content_id=content.id,
            brand_id=content.brand_id,
            actor_id=membership.user_id,
            from_status=from_status,
            to_status=to_status,
            note=note,
        )
    )
    activity.record(
        db,
        brand_id=content.brand_id,
        actor_id=membership.user_id,
        action="content.transitioned",
        entity_type="content",
        entity_id=content.id,
        metadata={"from": from_status, "to": to_status},
    )
    db.flush()
    return content


# ---------------------------------------------------------------- history & versions

def list_events(db: Session, content_id: uuid.UUID) -> list[ApprovalEventResponse]:
    rows = db.execute(
        select(ApprovalEvent, User.name)
        .join(User, User.id == ApprovalEvent.actor_id)
        .where(ApprovalEvent.content_id == content_id)
        .order_by(ApprovalEvent.id)
    ).all()
    return [
        ApprovalEventResponse(
            id=event.id,
            actor_name=actor_name,
            from_status=ContentStatus(event.from_status),
            to_status=ContentStatus(event.to_status),
            note=event.note,
            created_at=event.created_at,
        )
        for event, actor_name in rows
    ]


def list_versions(db: Session, content_id: uuid.UUID) -> list[VersionSummaryResponse]:
    rows = db.execute(
        select(ContentVersion, User.name)
        .join(User, User.id == ContentVersion.created_by)
        .where(ContentVersion.content_id == content_id)
        .order_by(ContentVersion.version_number.desc())
    ).all()
    return [
        VersionSummaryResponse(
            id=version.id,
            version_number=version.version_number,
            title=version.title,
            created_by_name=author_name,
            created_at=version.created_at,
        )
        for version, author_name in rows
    ]


def get_version(
    db: Session, content_id: uuid.UUID, version_id: uuid.UUID
) -> VersionDetailResponse:
    row = db.execute(
        select(ContentVersion, User.name)
        .join(User, User.id == ContentVersion.created_by)
        .where(ContentVersion.id == version_id, ContentVersion.content_id == content_id)
    ).first()
    if row is None:
        raise NotFoundError("Version not found")
    version, author_name = row
    return VersionDetailResponse(
        id=version.id,
        version_number=version.version_number,
        title=version.title,
        created_by_name=author_name,
        created_at=version.created_at,
        body=version.body,
        attachments_manifest=version.attachments_manifest,
    )


# ---------------------------------------------------------------- comments

def list_comments(db: Session, content_id: uuid.UUID) -> list[CommentResponse]:
    rows = db.execute(
        select(Comment, User.name)
        .join(User, User.id == Comment.author_id)
        .where(Comment.content_id == content_id, Comment.deleted_at.is_(None))
        .order_by(Comment.created_at)
    ).all()
    return [
        CommentResponse(
            id=comment.id,
            author_id=comment.author_id,
            author_name=author_name,
            body=comment.body,
            created_at=comment.created_at,
        )
        for comment, author_name in rows
    ]


def add_comment(
    db: Session, content: ContentItem, membership: BrandMember, body: str
) -> CommentResponse:
    comment = Comment(content_id=content.id, author_id=membership.user_id, body=body)
    db.add(comment)
    db.flush()
    activity.record(
        db,
        brand_id=content.brand_id,
        actor_id=membership.user_id,
        action="comment.added",
        entity_type="comment",
        entity_id=comment.id,
        metadata={"content_id": str(content.id)},
    )
    author = db.get(User, membership.user_id)
    return CommentResponse(
        id=comment.id,
        author_id=comment.author_id,
        author_name=author.name,
        body=comment.body,
        created_at=comment.created_at,
    )
