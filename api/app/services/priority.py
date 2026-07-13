"""Trend priority, urgency, escalation, and expiry (FR-TREND-2/3/4/5).

Pure module — no database, no framework. Priority is computed at read time
(ADR-6): a time-dependent score can never go stale, and if assumption A10
proves false the whole formula collapses to a deadline sort by deleting this
file's `urgency_bonus` and ordering by `expiry_at`.

Formula (documented in-app via tooltip, FR-TREND-3):

    priority = type_weight + urgency_bonus
      type_weight : Trend 50 · Campaign 30 · Evergreen 10
      urgency     : 0 outside a 72h window before expiry, ramping linearly
                    to +50 at the expiry moment (only items with a deadline)
"""

from datetime import UTC, datetime

from app.models.enums import ContentStatus, ContentType

TYPE_WEIGHTS: dict[str, int] = {
    ContentType.TREND.value: 50,
    ContentType.CAMPAIGN.value: 30,
    ContentType.EVERGREEN.value: 10,
}
DEFAULT_TYPE_WEIGHT = 10

# Urgency ramps over the final 72 hours; escalation flags the final 24.
URGENCY_WINDOW_HOURS = 72
ESCALATION_HOURS = 24
MAX_URGENCY = 50

_UNRESOLVED_STATUSES = {ContentStatus.DRAFT.value, ContentStatus.IN_REVIEW.value}


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def hours_remaining(expiry_at: datetime | None, now: datetime) -> float | None:
    if expiry_at is None:
        return None
    return (_as_utc(expiry_at) - now).total_seconds() / 3600


def urgency_bonus(expiry_at: datetime | None, now: datetime) -> int:
    hours = hours_remaining(expiry_at, now)
    if hours is None or hours >= URGENCY_WINDOW_HOURS:
        return 0
    if hours <= 0:
        return MAX_URGENCY
    return round(MAX_URGENCY * (URGENCY_WINDOW_HOURS - hours) / URGENCY_WINDOW_HOURS)


def priority_score(content_type: str, expiry_at: datetime | None, now: datetime) -> int:
    return TYPE_WEIGHTS.get(content_type, DEFAULT_TYPE_WEIGHT) + urgency_bonus(expiry_at, now)


def is_expired(content_type: str, expiry_at: datetime | None, now: datetime) -> bool:
    """A trend item past its window (FR-TREND-5)."""
    hours = hours_remaining(expiry_at, now)
    return content_type == ContentType.TREND.value and hours is not None and hours <= 0


def is_escalated(
    content_type: str, status: str, expiry_at: datetime | None, now: datetime
) -> bool:
    """Trend content still unresolved within 24h of expiry (FR-TREND-4).

    Includes already-lapsed items — those are the most urgent, having missed
    the window while still in draft/review.
    """
    if content_type != ContentType.TREND.value or status not in _UNRESOLVED_STATUSES:
        return False
    hours = hours_remaining(expiry_at, now)
    return hours is not None and hours <= ESCALATION_HOURS
