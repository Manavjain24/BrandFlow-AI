import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.types import JsonVariant
from app.models.enums import BrandRole, InvitationStatus, values
from app.models.user import utcnow


class Brand(Base):
    __tablename__ = "brands"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    # Required core (FR-BRAND-1).
    name: Mapped[str] = mapped_column(String(120))
    industry: Mapped[str] = mapped_column(String(120))
    target_audience: Mapped[str] = mapped_column(Text)
    tone_of_voice: Mapped[str] = mapped_column(Text)
    # Optional extended profile (FR-BRAND-2, basis A5) — never gates content.
    mission: Mapped[str | None] = mapped_column(Text, default=None)
    vision: Mapped[str | None] = mapped_column(Text, default=None)
    personality: Mapped[str | None] = mapped_column(Text, default=None)
    guidelines: Mapped[str | None] = mapped_column(Text, default=None)
    positioning: Mapped[str | None] = mapped_column(Text, default=None)
    usp: Mapped[str | None] = mapped_column(Text, default=None)
    # Structured lists (FR-BRAND-3) — arrays of strings.
    competitors: Mapped[list[str]] = mapped_column(JsonVariant, default=list)
    products: Mapped[list[str]] = mapped_column(JsonVariant, default=list)
    services: Mapped[list[str]] = mapped_column(JsonVariant, default=list)
    forbidden_words: Mapped[list[str]] = mapped_column(JsonVariant, default=list)
    preferred_ctas: Mapped[list[str]] = mapped_column(JsonVariant, default=list)

    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class BrandMember(Base):
    __tablename__ = "brand_members"
    __table_args__ = (
        CheckConstraint(f"role IN ({values(BrandRole)})", name="role_valid"),
    )

    brand_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("brands.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    role: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class BrandInvitation(Base):
    __tablename__ = "brand_invitations"
    __table_args__ = (
        CheckConstraint(f"role IN ({values(BrandRole)})", name="role_valid"),
        CheckConstraint(f"status IN ({values(InvitationStatus)})", name="status_valid"),
        # At most one *live* invitation per (brand, email) — a partial unique
        # index so a revoked invite can be re-sent (FR-BRAND-4).
        Index(
            "uq_brand_invitations_live",
            "brand_id",
            "email",
            unique=True,
            sqlite_where=text("status = 'pending'"),
            postgresql_where=text("status = 'pending'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    brand_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("brands.id", ondelete="CASCADE"), index=True
    )
    email: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default=InvitationStatus.PENDING.value)
    invited_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
