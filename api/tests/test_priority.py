"""Unit tests for the pure priority module (FR-TREND-2/3/4/5)."""

from datetime import UTC, datetime, timedelta

from app.services import priority

NOW = datetime(2026, 7, 13, 12, 0, tzinfo=UTC)


def _in(hours: float) -> datetime:
    return NOW + timedelta(hours=hours)


# ---------------------------------------------------------------- type weights

def test_type_weights_rank_correctly() -> None:
    assert priority.priority_score("evergreen", None, NOW) == 10
    assert priority.priority_score("campaign", None, NOW) == 30
    # A trend far from expiry has no urgency yet — just its base weight.
    assert priority.priority_score("trend", _in(200), NOW) == 50


# ---------------------------------------------------------------- urgency ramp

def test_urgency_zero_outside_window() -> None:
    assert priority.urgency_bonus(_in(72), NOW) == 0
    assert priority.urgency_bonus(_in(100), NOW) == 0


def test_urgency_ramps_to_max_at_expiry() -> None:
    assert priority.urgency_bonus(_in(36), NOW) == 25  # halfway through 72h
    assert priority.urgency_bonus(_in(0.0001), NOW) > 49
    assert priority.urgency_bonus(_in(0), NOW) == 50
    assert priority.urgency_bonus(_in(-5), NOW) == 50  # past expiry stays maxed


def test_trend_near_expiry_outranks_fresh_campaign() -> None:
    trend = priority.priority_score("trend", _in(2), NOW)
    campaign = priority.priority_score("campaign", None, NOW)
    assert trend > campaign


# ---------------------------------------------------------------- escalation

def test_escalation_only_for_unresolved_trend_within_24h() -> None:
    assert priority.is_escalated("trend", "in_review", _in(10), NOW) is True
    assert priority.is_escalated("trend", "draft", _in(1), NOW) is True
    # Past expiry but still unresolved — most urgent, still escalated.
    assert priority.is_escalated("trend", "in_review", _in(-2), NOW) is True
    # Outside the window.
    assert priority.is_escalated("trend", "draft", _in(48), NOW) is False
    # Resolved states never escalate.
    assert priority.is_escalated("trend", "approved", _in(1), NOW) is False
    assert priority.is_escalated("trend", "published", _in(1), NOW) is False
    # Non-trend never escalates.
    assert priority.is_escalated("campaign", "in_review", _in(1), NOW) is False


# ---------------------------------------------------------------- expiry

def test_is_expired() -> None:
    assert priority.is_expired("trend", _in(-1), NOW) is True
    assert priority.is_expired("trend", _in(1), NOW) is False
    assert priority.is_expired("evergreen", None, NOW) is False
