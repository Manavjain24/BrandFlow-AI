from pydantic import BaseModel

from app.models.enums import BrandRole
from app.schemas.content import ContentSummaryResponse


class DashboardResponse(BaseModel):
    """Role-aware brand dashboard (FR-DASH-1/2/3). The requesting user's role
    is included so the client can arrange the cards (queue-first for
    managers, my-work-first for creators)."""

    my_role: BrandRole

    # Manager/admin surfaces (P1/P2/P3).
    pending_count: int
    pending_approvals: list[ContentSummaryResponse]
    escalations: list[ContentSummaryResponse]
    revision_requests: list[ContentSummaryResponse]

    # Creator surface.
    my_work: list[ContentSummaryResponse]

    # Shared KPIs.
    avg_approval_time_hours: float | None
    active_trends: list[ContentSummaryResponse]
    recent_published: list[ContentSummaryResponse]

    # AI review KPIs (FR-DASH-2, basis A6) — null until reviews exist.
    reviewed_count: int
    brand_score: int | None
    originality_score: int | None
