"""Content-operations analytics (FR-ANLT-1/2).

Pure reads over the approval-event spine (ADR-7): every metric is derived
from immutable ApprovalEvents plus content timestamps — no separate capture
path to drift. The dashboard reuses `average_approval_time_hours` here so the
two surfaces always agree.
"""

import uuid
from collections import defaultdict
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ApprovalEvent, ContentItem, User
from app.models.enums import ContentStatus, ContentType
from app.schemas.analytics import (
    AnalyticsResponse,
    Bottleneck,
    RevisionBucket,
    WaitingItem,
)

ALLOWED_PERIODS = (7, 30, 90)
_DECISIONS = {
    ContentStatus.APPROVED.value,
    ContentStatus.REVISION_REQUESTED.value,
    ContentStatus.REJECTED.value,
}


def _now() -> datetime:
    return datetime.now(UTC)


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _events_by_content(db: Session, brand_id: uuid.UUID) -> dict[uuid.UUID, list[ApprovalEvent]]:
    events = db.scalars(
        select(ApprovalEvent)
        .where(ApprovalEvent.brand_id == brand_id)
        .order_by(ApprovalEvent.id)
    ).all()
    grouped: dict[uuid.UUID, list[ApprovalEvent]] = defaultdict(list)
    for event in events:
        grouped[event.content_id].append(event)
    return grouped


def _mean(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 1) if values else None


def average_approval_time_hours(
    db: Session, brand_id: uuid.UUID, cutoff: datetime
) -> tuple[float | None, int]:
    """First submit → first approval, over items approved on/after `cutoff`.
    Shared with the dashboard so both surfaces report the same number."""
    deltas: list[float] = []
    for events in _events_by_content(db, brand_id).values():
        submit = next(
            (e for e in events if e.to_status == ContentStatus.IN_REVIEW.value), None
        )
        approve = next(
            (e for e in events if e.to_status == ContentStatus.APPROVED.value), None
        )
        if submit and approve and _as_utc(approve.created_at) >= cutoff:
            elapsed = _as_utc(approve.created_at) - _as_utc(submit.created_at)
            deltas.append(elapsed.total_seconds() / 3600)
    return _mean(deltas), len(deltas)


def _revision_distribution(counts: list[int]) -> list[RevisionBucket]:
    buckets = {"0": 0, "1": 0, "2": 0, "3+": 0}
    for count in counts:
        key = "3+" if count >= 3 else str(count)
        buckets[key] += 1
    return [RevisionBucket(label=label, items=items) for label, items in buckets.items()]


def get_analytics(db: Session, brand_id: uuid.UUID, period_days: int) -> AnalyticsResponse:
    now = _now()
    cutoff = now - timedelta(days=period_days)
    grouped = _events_by_content(db, brand_id)

    approval_deltas: list[float] = []
    per_approver_hours: dict[uuid.UUID, list[float]] = defaultdict(list)
    revision_counts: dict[uuid.UUID, int] = {}  # items that entered review in window

    for content_id, events in grouped.items():
        last_in_review: datetime | None = None
        entered_in_window = False
        revisions = 0
        for event in events:
            when = _as_utc(event.created_at)
            if event.to_status == ContentStatus.IN_REVIEW.value:
                last_in_review = when
                if when >= cutoff:
                    entered_in_window = True
            elif event.to_status in _DECISIONS and when >= cutoff and last_in_review is not None:
                per_approver_hours[event.actor_id].append(
                    (when - last_in_review).total_seconds() / 3600
                )
                if event.to_status == ContentStatus.REVISION_REQUESTED.value:
                    revisions += 1

        submit = next(
            (e for e in events if e.to_status == ContentStatus.IN_REVIEW.value), None
        )
        approve = next(
            (e for e in events if e.to_status == ContentStatus.APPROVED.value), None
        )
        if submit and approve and _as_utc(approve.created_at) >= cutoff:
            approval_deltas.append(
                (_as_utc(approve.created_at) - _as_utc(submit.created_at)).total_seconds() / 3600
            )
        if entered_in_window:
            revision_counts[content_id] = revisions

    # Bottlenecks — per approver, with names.
    approver_ids = list(per_approver_hours.keys())
    names = {
        user.id: user.name
        for user in db.scalars(select(User).where(User.id.in_(approver_ids)))
    } if approver_ids else {}
    bottlenecks = sorted(
        (
            Bottleneck(
                approver_name=names.get(actor_id, "Unknown"),
                decisions=len(hours),
                avg_time_in_review_hours=round(sum(hours) / len(hours), 1),
            )
            for actor_id, hours in per_approver_hours.items()
        ),
        key=lambda b: b.avg_time_in_review_hours,
        reverse=True,
    )

    # Longest-waiting items currently in review.
    in_review = db.scalars(
        select(ContentItem).where(
            ContentItem.brand_id == brand_id,
            ContentItem.deleted_at.is_(None),
            ContentItem.status == ContentStatus.IN_REVIEW.value,
        )
    ).all()
    waiting: list[WaitingItem] = []
    for item in in_review:
        events = grouped.get(item.id, [])
        submits = [e for e in events if e.to_status == ContentStatus.IN_REVIEW.value]
        if submits:
            since = _as_utc(submits[-1].created_at)
            waiting.append(
                WaitingItem(
                    content_id=item.id,
                    title=item.title,
                    waiting_hours=round((now - since).total_seconds() / 3600, 1),
                )
            )
    waiting.sort(key=lambda w: w.waiting_hours, reverse=True)

    # Publishing speed + trend on-time, over items published in window.
    published = db.scalars(
        select(ContentItem).where(
            ContentItem.brand_id == brand_id,
            ContentItem.deleted_at.is_(None),
            ContentItem.status == ContentStatus.PUBLISHED.value,
            ContentItem.published_at >= cutoff,
        )
    ).all()
    publish_speeds = [
        (_as_utc(item.published_at) - _as_utc(item.created_at)).total_seconds() / 3600
        for item in published
    ]
    trend_published = [item for item in published if item.content_type == ContentType.TREND.value]
    trend_on_time = sum(
        1
        for item in trend_published
        if item.expiry_at and _as_utc(item.published_at) <= _as_utc(item.expiry_at)
    )
    trend_rate = (
        round(trend_on_time / len(trend_published), 2) if trend_published else None
    )

    revision_values = list(revision_counts.values())
    return AnalyticsResponse(
        period_days=period_days,
        approvals_count=len(approval_deltas),
        avg_approval_time_hours=_mean(approval_deltas),
        bottlenecks=bottlenecks,
        longest_waiting=waiting[:10],
        revision_sample=len(revision_values),
        revision_avg=(round(sum(revision_values) / len(revision_values), 2)
                      if revision_values else None),
        revision_distribution=_revision_distribution(revision_values),
        published_count=len(published),
        publishing_speed_hours=_mean(publish_speeds),
        trend_published=len(trend_published),
        trend_on_time=trend_on_time,
        trend_on_time_rate=trend_rate,
    )
