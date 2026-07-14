"""Pure unit tests for the priority formula (FR-TREND-2/3/4/5, NFR-9)."""

from datetime import UTC, datetime, timedelta

from app.models.enums import ContentStatus, ContentType
from app.services import priority

NOW = datetime(2026, 7, 14, 12, 0, tzinfo=UTC)
TREND = ContentType.TREND.value
CAMPAIGN = ContentType.CAMPAIGN.value
EVERGREEN = ContentType.EVERGREEN.value


def _in(hours: float) -> datetime:
    return NOW + timedelta(hours=hours)


# ---------------------------------------------------------------- type weights

def test_type_weights_without_deadline() -> None:
    assert priority.priority_score(TREND, None, NOW) == 50
    assert priority.priority_score(CAMPAIGN, None, NOW) == 30
    assert priority.priority_score(EVERGREEN, None, NOW) == 10
    # Unknown type falls back to the evergreen weight.
    assert priority.priority_score("mystery", None, NOW) == 10


# ---------------------------------------------------------------- urgency ramp

def test_urgency_zero_outside_window() -> None:
    assert priority.urgency_bonus(_in(100), NOW) == 0
    assert priority.urgency_bonus(_in(72), NOW) == 0  # exactly at the boundary


def test_urgency_ramps_toward_expiry() -> None:
    # Half-way through the 72h window → half of the +50 max.
    assert priority.urgency_bonus(_in(36), NOW) == 25
    # Just before expiry → near the max.
    assert priority.urgency_bonus(_in(1), NOW) == 49


def test_urgency_maxes_at_and_past_expiry() -> None:
    assert priority.urgency_bonus(_in(0), NOW) == 50
    assert priority.urgency_bonus(_in(-5), NOW) == 50


def test_priority_monotonic_as_deadline_approaches() -> None:
    scores = [priority.priority_score(TREND, _in(h), NOW) for h in (80, 48, 24, 6, 0)]
    assert scores == sorted(scores)  # never decreases as expiry nears


def test_urgent_trend_outranks_fresh_campaign() -> None:
    urgent_trend = priority.priority_score(TREND, _in(3), NOW)
    fresh_campaign = priority.priority_score(CAMPAIGN, _in(200), NOW)
    assert urgent_trend > fresh_campaign


# ---------------------------------------------------------------- expiry

def test_is_expired_only_for_lapsed_trends() -> None:
    assert priority.is_expired(TREND, _in(-1), NOW) is True
    assert priority.is_expired(TREND, _in(1), NOW) is False
    # Non-trend types are never "expired" even past a campaign date.
    assert priority.is_expired(CAMPAIGN, _in(-1), NOW) is False
    assert priority.is_expired(EVERGREEN, None, NOW) is False


# ---------------------------------------------------------------- escalation

def test_escalation_within_24h_while_unresolved() -> None:
    for status in (ContentStatus.DRAFT.value, ContentStatus.IN_REVIEW.value):
        assert priority.is_escalated(TREND, status, _in(6), NOW) is True


def test_escalation_includes_lapsed_items() -> None:
    assert priority.is_escalated(TREND, ContentStatus.IN_REVIEW.value, _in(-2), NOW) is True


def test_no_escalation_when_resolved_or_far_out() -> None:
    # Far from expiry.
    assert priority.is_escalated(TREND, ContentStatus.IN_REVIEW.value, _in(48), NOW) is False
    # Already approved — no longer the reviewer's problem.
    assert priority.is_escalated(TREND, ContentStatus.APPROVED.value, _in(2), NOW) is False
    # Non-trend content never escalates.
    assert priority.is_escalated(CAMPAIGN, ContentStatus.IN_REVIEW.value, _in(2), NOW) is False
