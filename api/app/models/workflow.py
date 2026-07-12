import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.types import BigIntPk, JsonVariant
from app.models.enums import AIReviewStatus, values
from app.models.user import utcnow


class ApprovalEvent(Base):
    """Immutable, append-only workflow spine (FR-APPR-5, database_design.md §3.4).

    Approval history and every analytics metric are reads over this stream;
    there is no UPDATE/DELETE path in the application.
    """

    __tablename__ = "approval_events"
    __table_args__ = (
        Index("ix_approval_events_content", "content_id", "id"),
        Index("ix_approval_events_brand_created", "brand_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigIntPk, primary_key=True, autoincrement=True)
    content_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("content_items.id", ondelete="CASCADE")
    )
    # Denormalized so analytics never joins through soft-deleted content.
    brand_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("brands.id", ondelete="CASCADE"))
    actor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    from_status: Mapped[str] = mapped_column(String(30))
    to_status: Mapped[str] = mapped_column(String(30))
    note: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Comment(Base):
    """Single feedback home per content item (FR-APPR-6) — the P4 fix."""

    __tablename__ = "comments"
    __table_args__ = (Index("ix_comments_content_created", "content_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    content_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("content_items.id", ondelete="CASCADE")
    )
    author_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    body: Mapped[str] = mapped_column(Text)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AIReview(Base):
    """Advisory review per content version (FR-AI-1..4). One per version."""

    __tablename__ = "ai_reviews"
    __table_args__ = (
        CheckConstraint(f"status IN ({values(AIReviewStatus)})", name="status_valid"),
        CheckConstraint(
            "brand_consistency IS NULL OR brand_consistency BETWEEN 0 AND 100",
            name="brand_consistency_range",
        ),
        CheckConstraint(
            "originality IS NULL OR originality BETWEEN 0 AND 100",
            name="originality_range",
        ),
        CheckConstraint(
            "tone_match IS NULL OR tone_match BETWEEN 0 AND 100",
            name="tone_match_range",
        ),
        CheckConstraint(
            "readability IS NULL OR readability BETWEEN 0 AND 100",
            name="readability_range",
        ),
        CheckConstraint(
            "cta_quality IS NULL OR cta_quality BETWEEN 0 AND 100",
            name="cta_quality_range",
        ),
        CheckConstraint(
            "audience_match IS NULL OR audience_match BETWEEN 0 AND 100",
            name="audience_match_range",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    content_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("content_versions.id", ondelete="CASCADE"), unique=True
    )
    status: Mapped[str] = mapped_column(String(20), default=AIReviewStatus.PENDING.value)
    brand_consistency: Mapped[int | None] = mapped_column(SmallInteger, default=None)
    originality: Mapped[int | None] = mapped_column(SmallInteger, default=None)
    tone_match: Mapped[int | None] = mapped_column(SmallInteger, default=None)
    readability: Mapped[int | None] = mapped_column(SmallInteger, default=None)
    cta_quality: Mapped[int | None] = mapped_column(SmallInteger, default=None)
    audience_match: Mapped[int | None] = mapped_column(SmallInteger, default=None)
    findings: Mapped[list[dict]] = mapped_column(JsonVariant, default=list)
    suggestions: Mapped[list[str]] = mapped_column(JsonVariant, default=list)
    model: Mapped[str | None] = mapped_column(String(100), default=None)
    error: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class ActivityLog(Base):
    """Append-only per-brand audit trail (FR-LOG-1/2)."""

    __tablename__ = "activity_logs"
    __table_args__ = (
        Index("ix_activity_logs_brand_created", "brand_id", "created_at"),
        Index("ix_activity_logs_brand_actor", "brand_id", "actor_id"),
    )

    id: Mapped[int] = mapped_column(BigIntPk, primary_key=True, autoincrement=True)
    brand_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("brands.id", ondelete="CASCADE"))
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), default=None
    )
    action: Mapped[str] = mapped_column(String(60))
    entity_type: Mapped[str] = mapped_column(String(30))
    entity_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    log_metadata: Mapped[dict] = mapped_column("metadata", JsonVariant, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
