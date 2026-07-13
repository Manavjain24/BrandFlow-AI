import uuid

from fastapi import APIRouter, status

from app.api.deps import (
    BrandAdminCtx,
    BrandManagerCtx,
    BrandMemberCtx,
    CurrentUser,
    DbSession,
)
from app.schemas.brand import (
    BrandCreateRequest,
    BrandResponse,
    BrandSummaryResponse,
    BrandUpdateRequest,
    InvitationResponse,
    InviteRequest,
    InviteResult,
    MemberResponse,
    RoleUpdateRequest,
)
from app.services import brand_service, member_service

router = APIRouter(prefix="/brands", tags=["brands"])


@router.post("", response_model=BrandResponse, status_code=status.HTTP_201_CREATED)
def create_brand(data: BrandCreateRequest, user: CurrentUser, db: DbSession) -> BrandResponse:
    brand = brand_service.create_brand(db, user, data)
    return brand_service.to_response(brand, role="admin")


@router.get("", response_model=list[BrandSummaryResponse])
def list_my_brands(user: CurrentUser, db: DbSession) -> list[BrandSummaryResponse]:
    return brand_service.list_my_brands(db, user)


@router.get("/{brand_id}", response_model=BrandResponse)
def get_brand(ctx: BrandMemberCtx) -> BrandResponse:
    return brand_service.to_response(ctx.brand, role=ctx.membership.role)


@router.patch("/{brand_id}", response_model=BrandResponse)
def update_brand(data: BrandUpdateRequest, ctx: BrandManagerCtx, db: DbSession) -> BrandResponse:
    brand = brand_service.update_brand(db, ctx.brand, ctx.user, data)
    return brand_service.to_response(brand, role=ctx.membership.role)


# ---------------------------------------------------------------- members

@router.get("/{brand_id}/members", response_model=list[MemberResponse])
def list_members(ctx: BrandMemberCtx, db: DbSession) -> list[MemberResponse]:
    return member_service.list_members(db, ctx.brand)


@router.post(
    "/{brand_id}/members", response_model=InviteResult, status_code=status.HTTP_201_CREATED
)
def invite_member(data: InviteRequest, ctx: BrandAdminCtx, db: DbSession) -> InviteResult:
    return member_service.invite(db, ctx.brand, ctx.user, data.email, data.role)


@router.patch("/{brand_id}/members/{user_id}", response_model=MemberResponse)
def change_member_role(
    user_id: uuid.UUID, data: RoleUpdateRequest, ctx: BrandAdminCtx, db: DbSession
) -> MemberResponse:
    return member_service.change_role(db, ctx.brand, ctx.user, user_id, data.role)


@router.delete("/{brand_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(user_id: uuid.UUID, ctx: BrandAdminCtx, db: DbSession) -> None:
    member_service.remove_member(db, ctx.brand, ctx.user, user_id)


# ---------------------------------------------------------------- invitations

@router.get("/{brand_id}/invitations", response_model=list[InvitationResponse])
def list_invitations(ctx: BrandAdminCtx, db: DbSession) -> list[InvitationResponse]:
    return member_service.list_invitations(db, ctx.brand)


@router.delete("/{brand_id}/invitations/{invitation_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_invitation(invitation_id: uuid.UUID, ctx: BrandAdminCtx, db: DbSession) -> None:
    member_service.revoke_invitation(db, ctx.brand, ctx.user, invitation_id)
