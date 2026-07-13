import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.enums import BrandRole

# The 4 required + 11 optional profile fields (FR-BRAND-6 completeness).
TOTAL_PROFILE_FIELDS = 15

MAX_LIST_ITEMS = 50
MAX_ITEM_LENGTH = 60


def _clean_string_list(items: list[str]) -> list[str]:
    """Strip entries, drop empties, reject case-insensitive duplicates (FR-BRAND-3)."""
    cleaned: list[str] = []
    seen: set[str] = set()
    for raw in items:
        item = raw.strip()
        if not item:
            continue
        if len(item) > MAX_ITEM_LENGTH:
            raise ValueError(f"Entries must be at most {MAX_ITEM_LENGTH} characters")
        key = item.lower()
        if key in seen:
            raise ValueError(f"Duplicate entry: {item}")
        seen.add(key)
        cleaned.append(item)
    if len(cleaned) > MAX_LIST_ITEMS:
        raise ValueError(f"At most {MAX_LIST_ITEMS} entries allowed")
    return cleaned


_LIST_FIELDS = ("competitors", "products", "services", "forbidden_words", "preferred_ctas")


class _BrandProfileFields(BaseModel):
    """Optional extended profile (FR-BRAND-2, basis A5) — never gates anything."""

    mission: str | None = Field(default=None, max_length=2000)
    vision: str | None = Field(default=None, max_length=2000)
    personality: str | None = Field(default=None, max_length=2000)
    guidelines: str | None = Field(default=None, max_length=5000)
    positioning: str | None = Field(default=None, max_length=2000)
    usp: str | None = Field(default=None, max_length=2000)
    competitors: list[str] = Field(default_factory=list)
    products: list[str] = Field(default_factory=list)
    services: list[str] = Field(default_factory=list)
    forbidden_words: list[str] = Field(default_factory=list)
    preferred_ctas: list[str] = Field(default_factory=list)

    clean_lists = field_validator(*_LIST_FIELDS)(_clean_string_list)


class BrandCreateRequest(_BrandProfileFields):
    # Required core (FR-BRAND-1).
    name: str = Field(min_length=1, max_length=120)
    industry: str = Field(min_length=1, max_length=120)
    target_audience: str = Field(min_length=1, max_length=2000)
    tone_of_voice: str = Field(min_length=1, max_length=2000)


class BrandUpdateRequest(_BrandProfileFields):
    """Partial update — omitted fields stay untouched."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    industry: str | None = Field(default=None, min_length=1, max_length=120)
    target_audience: str | None = Field(default=None, min_length=1, max_length=2000)
    tone_of_voice: str | None = Field(default=None, min_length=1, max_length=2000)
    # Distinguish "not sent" from "sent as empty/None".
    model_config = ConfigDict(extra="forbid")


class BrandResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    industry: str
    target_audience: str
    tone_of_voice: str
    mission: str | None
    vision: str | None
    personality: str | None
    guidelines: str | None
    positioning: str | None
    usp: str | None
    competitors: list[str]
    products: list[str]
    services: list[str]
    forbidden_words: list[str]
    preferred_ctas: list[str]
    created_at: datetime
    updated_at: datetime
    # Enriched per-request:
    my_role: BrandRole
    completed_fields: int
    total_fields: int = TOTAL_PROFILE_FIELDS


class BrandSummaryResponse(BaseModel):
    """Brand switcher entry (FR-BRAND-5)."""

    id: uuid.UUID
    name: str
    industry: str
    my_role: BrandRole


class MemberResponse(BaseModel):
    user_id: uuid.UUID
    name: str
    email: EmailStr
    role: BrandRole
    joined_at: datetime


class InviteRequest(BaseModel):
    email: EmailStr
    role: BrandRole


class InvitationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    role: BrandRole
    status: str
    created_at: datetime


class InviteResult(BaseModel):
    """Inviting an existing account attaches immediately; otherwise pending."""

    attached_existing_user: bool
    member: MemberResponse | None = None
    invitation: InvitationResponse | None = None


class RoleUpdateRequest(BaseModel):
    role: BrandRole
