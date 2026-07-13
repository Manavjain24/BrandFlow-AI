"""Brand workspace business logic (FR-BRAND-1/2/5/6)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Brand, BrandMember, User
from app.models.enums import BrandRole
from app.schemas.brand import (
    TOTAL_PROFILE_FIELDS,
    BrandCreateRequest,
    BrandResponse,
    BrandSummaryResponse,
    BrandUpdateRequest,
)
from app.services import activity

_PROFILE_FIELDS = (
    "name",
    "industry",
    "target_audience",
    "tone_of_voice",
    "mission",
    "vision",
    "personality",
    "guidelines",
    "positioning",
    "usp",
    "competitors",
    "products",
    "services",
    "forbidden_words",
    "preferred_ctas",
)


def _completed_fields(brand: Brand) -> int:
    return sum(1 for field in _PROFILE_FIELDS if getattr(brand, field))


def to_response(brand: Brand, role: str) -> BrandResponse:
    return BrandResponse(
        **{field: getattr(brand, field) for field in _PROFILE_FIELDS},
        id=brand.id,
        created_at=brand.created_at,
        updated_at=brand.updated_at,
        my_role=BrandRole(role),
        completed_fields=_completed_fields(brand),
        total_fields=TOTAL_PROFILE_FIELDS,
    )


def create_brand(db: Session, user: User, data: BrandCreateRequest) -> Brand:
    """FR-BRAND-1: the creator becomes the brand's Admin."""
    brand = Brand(**data.model_dump(), created_by=user.id)
    db.add(brand)
    db.flush()
    db.add(BrandMember(brand_id=brand.id, user_id=user.id, role=BrandRole.ADMIN.value))
    activity.record(
        db,
        brand_id=brand.id,
        actor_id=user.id,
        action="brand.created",
        entity_type="brand",
        entity_id=brand.id,
    )
    return brand


def update_brand(db: Session, brand: Brand, actor: User, data: BrandUpdateRequest) -> Brand:
    changes = data.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(brand, field, value)
    if changes:
        activity.record(
            db,
            brand_id=brand.id,
            actor_id=actor.id,
            action="brand.updated",
            entity_type="brand",
            entity_id=brand.id,
            metadata={"fields": sorted(changes.keys())},
        )
    db.flush()
    return brand


def list_my_brands(db: Session, user: User) -> list[BrandSummaryResponse]:
    """FR-BRAND-5: everything the user belongs to, with their role per brand."""
    rows = db.execute(
        select(Brand, BrandMember.role)
        .join(BrandMember, BrandMember.brand_id == Brand.id)
        .where(BrandMember.user_id == user.id)
        .order_by(Brand.name)
    ).all()
    return [
        BrandSummaryResponse(
            id=brand.id, name=brand.name, industry=brand.industry, my_role=BrandRole(role)
        )
        for brand, role in rows
    ]
