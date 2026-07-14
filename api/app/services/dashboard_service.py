"""Brand dashboard aggregation (FR-DASH-1/2/3).

Pure reads over the approval-event spine, content, and AI reviews — no new
data capture. Everything a manager needs to break the approval bottleneck in
one screen (P1/P2/P3).
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import AIReview, BrandMember, ContentItem, ContentVersion
from app.models.enums import AIReviewStatus, ContentStatus, ContentType
from app.schemas.content import ContentSummaryResponse
from app.schemas.dashboard import DashboardResponse
from app.services import analytics_service, content_service, priority

WINDOW_DAYS = 30
LIST_LIMIT = 20


def _now() -> datetime:
    return datetime.now(UTC)


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _by_priority(rows: list[ContentItem], now: datetime) -> list[ContentItem]:
    return sorted(
        rows,
        key=lambda c: priority.priority_score(c.content_type, c.expiry_at, now),
        reverse=True,
    )


def _live(brand_id: uuid.UUID):
    return (ContentItem.brand_id == brand_id) & ContentItem.deleted_at.is_(None)


def _status_items(
    db: Session, brand_id: uuid.UUID, status: ContentStatus, now: datetime
) -> list[ContentSummaryResponse]:
    rows = db.scalars(
        select(ContentItem).where(_live(brand_id), ContentItem.status == status.value)
    ).all()
    return content_service.to_summaries(db, _by_priority(list(rows), now)[:LIST_LIMIT], now)


def _pending_count(db: Session, brand_id: uuid.UUID) -> int:
    return db.scalar(
        select(func.count())
        .select_from(ContentItem)
        .where(_live(brand_id), ContentItem.status == ContentStatus.IN_REVIEW.value)
    ) or 0


def _active_trends(db: Session, brand_id: uuid.UUID, now: datetime) -> list[ContentSummaryResponse]:
    rows = db.scalars(
        select(ContentItem).where(
            _live(brand_id),
            ContentItem.content_type == ContentType.TREND.value,
            ContentItem.status != ContentStatus.PUBLISHED.value,
            ContentItem.expiry_at > now,
        )
    ).all()
    return content_service.to_summaries(db, _by_priority(list(rows), now)[:LIST_LIMIT], now)


def _recent_published(
    db: Session, brand_id: uuid.UUID, now: datetime
) -> list[ContentSummaryResponse]:
    rows = db.scalars(
        select(ContentItem)
        .where(_live(brand_id), ContentItem.status == ContentStatus.PUBLISHED.value)
        .order_by(ContentItem.published_at.desc())
        .limit(10)
    ).all()
    return content_service.to_summaries(db, list(rows), now)


def _my_work(
    db: Session, brand_id: uuid.UUID, user_id: uuid.UUID, now: datetime
) -> list[ContentSummaryResponse]:
    from app.models import ContentAssignee

    rows = db.scalars(
        select(ContentItem)
        .where(
            _live(brand_id),
            ContentItem.status.notin_(
                [ContentStatus.PUBLISHED.value, ContentStatus.REJECTED.value]
            ),
            ContentItem.id.in_(
                select(ContentAssignee.content_id).where(ContentAssignee.user_id == user_id)
            ),
        )
    ).all()
    return content_service.to_summaries(db, _by_priority(list(rows), now)[:LIST_LIMIT], now)


def _avg_approval_time_hours(db: Session, brand_id: uuid.UUID, now: datetime) -> float | None:
    """Rolling-30-day average, delegated to the analytics service so the
    dashboard and analytics page always report the same figure."""
    cutoff = now - timedelta(days=WINDOW_DAYS)
    average, _count = analytics_service.average_approval_time_hours(db, brand_id, cutoff)
    return average


def _ai_kpis(db: Session, brand_id: uuid.UUID, now: datetime) -> tuple[int, int | None, int | None]:
    """Brand & originality scores = averages of complete reviews in-window."""
    cutoff = now - timedelta(days=WINDOW_DAYS)
    row = db.execute(
        select(
            func.count(),
            func.avg(AIReview.brand_consistency),
            func.avg(AIReview.originality),
        )
        .select_from(AIReview)
        .join(ContentVersion, ContentVersion.id == AIReview.content_version_id)
        .join(ContentItem, ContentItem.id == ContentVersion.content_id)
        .where(
            ContentItem.brand_id == brand_id,
            AIReview.status == AIReviewStatus.COMPLETE.value,
            AIReview.created_at >= cutoff,
        )
    ).one()
    count, brand_avg, originality_avg = row
    brand_score = round(brand_avg) if brand_avg is not None else None
    originality_score = round(originality_avg) if originality_avg is not None else None
    return count, brand_score, originality_score


def get_dashboard(
    db: Session, brand_id: uuid.UUID, membership: BrandMember, user_id: uuid.UUID
) -> DashboardResponse:
    now = _now()
    reviewed_count, brand_score, originality_score = _ai_kpis(db, brand_id, now)
    return DashboardResponse(
        my_role=membership.role,
        pending_count=_pending_count(db, brand_id),
        pending_approvals=_status_items(db, brand_id, ContentStatus.IN_REVIEW, now),
        escalations=content_service.list_escalations(db, brand_id),
        revision_requests=_status_items(db, brand_id, ContentStatus.REVISION_REQUESTED, now),
        my_work=_my_work(db, brand_id, user_id, now),
        avg_approval_time_hours=_avg_approval_time_hours(db, brand_id, now),
        active_trends=_active_trends(db, brand_id, now),
        recent_published=_recent_published(db, brand_id, now),
        reviewed_count=reviewed_count,
        brand_score=brand_score,
        originality_score=originality_score,
    )
