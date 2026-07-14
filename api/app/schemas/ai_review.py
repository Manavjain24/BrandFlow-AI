import uuid
from datetime import datetime

from pydantic import BaseModel

from app.models.enums import AIReviewStatus


class AIReviewScores(BaseModel):
    brand_consistency: int | None
    originality: int | None
    tone_match: int | None
    readability: int | None
    cta_quality: int | None
    audience_match: int | None


class AIReviewResponse(BaseModel):
    id: uuid.UUID
    content_version_id: uuid.UUID
    status: AIReviewStatus
    scores: AIReviewScores
    # Concrete, actionable flags (FR-AI-2) — shown as prominently as scores.
    findings: list[dict]
    suggestions: list[str]
    model: str | None
    error: str | None
    created_at: datetime
    completed_at: datetime | None
