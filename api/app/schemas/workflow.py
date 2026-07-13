import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import ContentStatus


class TransitionRequest(BaseModel):
    to_status: ContentStatus
    note: str | None = Field(default=None, max_length=2000)
    # Required when moving to SCHEDULED (FR-APPR-8).
    scheduled_for: datetime | None = None


class ApprovalEventResponse(BaseModel):
    id: int
    actor_name: str
    from_status: ContentStatus
    to_status: ContentStatus
    note: str | None
    created_at: datetime


class VersionSummaryResponse(BaseModel):
    id: uuid.UUID
    version_number: int
    title: str
    created_by_name: str
    created_at: datetime


class VersionDetailResponse(VersionSummaryResponse):
    body: str
    attachments_manifest: list[dict]


class CommentCreateRequest(BaseModel):
    body: str = Field(min_length=1, max_length=5000)


class CommentResponse(BaseModel):
    id: uuid.UUID
    author_id: uuid.UUID
    author_name: str
    body: str
    created_at: datetime
