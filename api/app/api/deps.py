import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.errors import ForbiddenError, NotFoundError, UnauthorizedError
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import Brand, BrandMember, ContentItem, User
from app.models.enums import ROLE_RANK, BrandRole

DbSession = Annotated[Session, Depends(get_db)]


def get_current_user(request: Request, db: DbSession) -> User:
    """Resolve the authenticated user from the Bearer access token (FR-AUTH-3)."""
    authorization = request.headers.get("Authorization", "")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise UnauthorizedError("Not authenticated")

    user_id = decode_access_token(token)
    if user_id is None:
        raise UnauthorizedError("Invalid or expired token")

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("Account is not active")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


@dataclass(frozen=True)
class BrandContext:
    """Resolved per-request brand access: who, where, and with what role."""

    brand: Brand
    membership: BrandMember
    user: User


def require_brand_role(min_role: BrandRole):  # noqa: ANN201 — returns a FastAPI dependency
    """Authorize a brand-scoped request (SEC-5, requirements.md §3.9).

    The brand id always comes from the path, never the body. Non-members get
    404 (existence hiding); members below `min_role` get 403.
    """

    def dependency(brand_id: uuid.UUID, user: CurrentUser, db: DbSession) -> BrandContext:
        brand = db.get(Brand, brand_id)
        membership = db.get(BrandMember, (brand_id, user.id))
        if brand is None or membership is None:
            raise NotFoundError("Brand not found")
        if ROLE_RANK[membership.role] < ROLE_RANK[min_role.value]:
            raise ForbiddenError(f"Requires the {min_role.value} role or higher")
        return BrandContext(brand=brand, membership=membership, user=user)

    return dependency


# Common access levels, used as: ctx: BrandMemberCtx
BrandMemberCtx = Annotated[BrandContext, Depends(require_brand_role(BrandRole.CREATOR))]
BrandManagerCtx = Annotated[BrandContext, Depends(require_brand_role(BrandRole.MANAGER))]
BrandAdminCtx = Annotated[BrandContext, Depends(require_brand_role(BrandRole.ADMIN))]


@dataclass(frozen=True)
class ContentContext:
    """Resolved access to one content item (via the owning brand's membership)."""

    content: ContentItem
    brand: Brand
    membership: BrandMember
    user: User


def get_content_context(content_id: uuid.UUID, user: CurrentUser, db: DbSession) -> ContentContext:
    """Authorize access to a content item (SEC-5): membership of the owning
    brand is required; outsiders and soft-deleted items get 404."""
    content = db.get(ContentItem, content_id)
    if content is None or content.deleted_at is not None:
        raise NotFoundError("Content not found")
    membership = db.get(BrandMember, (content.brand_id, user.id))
    if membership is None:
        raise NotFoundError("Content not found")
    brand = db.get(Brand, content.brand_id)
    return ContentContext(content=content, brand=brand, membership=membership, user=user)


ContentCtx = Annotated[ContentContext, Depends(get_content_context)]
