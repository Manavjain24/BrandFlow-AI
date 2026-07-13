"""Domain value sets, stored as VARCHAR + CHECK constraints (database_design.md §1.3).

Kept as StrEnum so application code gets exhaustiveness and typo safety while
the database stays trivially extensible (a CHECK swap, not an ALTER TYPE) —
e.g. a client-approval status if assumption A8 validates.
"""

from enum import StrEnum


class BrandRole(StrEnum):
    ADMIN = "admin"
    MANAGER = "manager"
    CREATOR = "creator"


# Permission ordering for require_brand_role (requirements.md §3.9).
ROLE_RANK: dict[str, int] = {
    BrandRole.CREATOR.value: 0,
    BrandRole.MANAGER.value: 1,
    BrandRole.ADMIN.value: 2,
}


class InvitationStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REVOKED = "revoked"


class ContentType(StrEnum):
    EVERGREEN = "evergreen"
    CAMPAIGN = "campaign"
    TREND = "trend"


class ContentStatus(StrEnum):
    DRAFT = "draft"
    IN_REVIEW = "in_review"
    REVISION_REQUESTED = "revision_requested"
    APPROVED = "approved"
    SCHEDULED = "scheduled"
    PUBLISHED = "published"
    REJECTED = "rejected"


class AIReviewStatus(StrEnum):
    PENDING = "pending"
    COMPLETE = "complete"
    FAILED = "failed"


def values(enum_cls: type[StrEnum]) -> str:
    """Render enum values for a CHECK constraint: 'a','b','c'."""
    return ", ".join(f"'{member.value}'" for member in enum_cls)
