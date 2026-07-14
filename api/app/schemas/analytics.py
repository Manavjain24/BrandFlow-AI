import uuid

from pydantic import BaseModel


class Bottleneck(BaseModel):
    approver_name: str
    decisions: int
    avg_time_in_review_hours: float


class WaitingItem(BaseModel):
    content_id: uuid.UUID
    title: str
    waiting_hours: float


class RevisionBucket(BaseModel):
    label: str  # "0", "1", "2", "3+"
    items: int


class AnalyticsResponse(BaseModel):
    """Content-operations analytics over a selectable window (FR-ANLT-1/2).

    All metrics are computed from the immutable approval-event stream. Sample
    sizes are returned so the client can show honest insufficient-data states
    instead of misleading charts (AC §8)."""

    period_days: int

    # Approval speed (P1).
    approvals_count: int
    avg_approval_time_hours: float | None

    # Bottlenecks (P2) — where content sits, and with whom.
    bottlenecks: list[Bottleneck]
    longest_waiting: list[WaitingItem]

    # Revision churn.
    revision_sample: int
    revision_avg: float | None
    revision_distribution: list[RevisionBucket]

    # Publishing speed (create → publish).
    published_count: int
    publishing_speed_hours: float | None

    # Trend success (A15) — labeled honestly as on-time publishing.
    trend_published: int
    trend_on_time: int
    trend_on_time_rate: float | None
