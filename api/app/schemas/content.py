import uuid
from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import ContentStatus, ContentType


def _validate_trend_expiry(content_type: str | None, expiry_at: datetime | None) -> None:
    if content_type == ContentType.TREND.value:
        if expiry_at is None:
            raise ValueError("Trend content requires an expiry date (FR-TREND-1)")
        now = datetime.now(UTC)
        aware = expiry_at if expiry_at.tzinfo else expiry_at.replace(tzinfo=UTC)
        if aware <= now:
            raise ValueError("Expiry must be in the future")


class ContentCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(default="", max_length=50_000)
    content_type: ContentType
    channel: str | None = Field(default=None, max_length=50)
    expiry_at: datetime | None = None

    @model_validator(mode="after")
    def check_trend_expiry(self) -> "ContentCreateRequest":
        _validate_trend_expiry(self.content_type.value, self.expiry_at)
        return self


class ContentUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=200)
    body: str | None = Field(default=None, max_length=50_000)
    content_type: ContentType | None = None
    channel: str | None = Field(default=None, max_length=50)
    expiry_at: datetime | None = None


class AssigneesUpdateRequest(BaseModel):
    user_ids: list[uuid.UUID] = Field(max_length=20)


class AssigneeResponse(BaseModel):
    user_id: uuid.UUID
    name: str


class AttachmentResponse(BaseModel):
    id: uuid.UUID
    file_name: str
    mime_type: str
    size_bytes: int
    url: str
    created_at: datetime


class ContentSummaryResponse(BaseModel):
    """List row (FR-CONT-7)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    content_type: ContentType
    status: ContentStatus
    channel: str | None
    expiry_at: datetime | None
    updated_at: datetime
    created_at: datetime
    author_name: str
    assignees: list[AssigneeResponse]
    # Trend priority (FR-TREND-2/3/4/5), computed at read time.
    priority_score: int
    is_escalated: bool
    is_expired: bool


class ContentDetailResponse(ContentSummaryResponse):
    body: str
    scheduled_for: datetime | None
    published_at: datetime | None
    created_by: uuid.UUID
    attachments: list[AttachmentResponse]
    # What the requesting user may do right now (drives UI affordances).
    can_edit: bool
    can_delete: bool
    available_transitions: list[ContentStatus]


class ContentListResponse(BaseModel):
    items: list[ContentSummaryResponse]
    total: int
    limit: int
    offset: int
