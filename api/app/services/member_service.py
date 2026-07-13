"""Membership & invitations (FR-BRAND-4, AC-BRAND-3)."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.models import Brand, BrandInvitation, BrandMember, User
from app.models.enums import BrandRole, InvitationStatus
from app.schemas.brand import (
    InvitationResponse,
    InviteResult,
    MemberResponse,
)
from app.services import activity


def _member_response(member: BrandMember, user: User) -> MemberResponse:
    return MemberResponse(
        user_id=user.id,
        name=user.name,
        email=user.email,
        role=BrandRole(member.role),
        joined_at=member.created_at,
    )


def list_members(db: Session, brand: Brand) -> list[MemberResponse]:
    rows = db.execute(
        select(BrandMember, User)
        .join(User, User.id == BrandMember.user_id)
        .where(BrandMember.brand_id == brand.id)
        .order_by(BrandMember.created_at)
    ).all()
    return [_member_response(member, user) for member, user in rows]


def list_invitations(db: Session, brand: Brand) -> list[InvitationResponse]:
    rows = db.scalars(
        select(BrandInvitation)
        .where(
            BrandInvitation.brand_id == brand.id,
            BrandInvitation.status == InvitationStatus.PENDING.value,
        )
        .order_by(BrandInvitation.created_at)
    ).all()
    return [InvitationResponse.model_validate(row) for row in rows]


def _add_member(
    db: Session, brand_id: uuid.UUID, user: User, role: BrandRole, actor_id: uuid.UUID
) -> BrandMember:
    member = BrandMember(brand_id=brand_id, user_id=user.id, role=role.value)
    db.add(member)
    activity.record(
        db,
        brand_id=brand_id,
        actor_id=actor_id,
        action="member.added",
        entity_type="user",
        entity_id=user.id,
        metadata={"role": role.value},
    )
    db.flush()
    return member


def invite(db: Session, brand: Brand, actor: User, email: str, role: BrandRole) -> InviteResult:
    """Existing accounts attach immediately; unknown emails get a pending invite."""
    email = email.lower()
    existing_user = db.scalar(select(User).where(User.email == email))

    if existing_user is not None:
        if db.get(BrandMember, (brand.id, existing_user.id)) is not None:
            raise ConflictError("This person is already a member of the brand")
        member = _add_member(db, brand.id, existing_user, role, actor.id)
        return InviteResult(
            attached_existing_user=True, member=_member_response(member, existing_user)
        )

    pending = db.scalar(
        select(BrandInvitation).where(
            BrandInvitation.brand_id == brand.id,
            BrandInvitation.email == email,
            BrandInvitation.status == InvitationStatus.PENDING.value,
        )
    )
    if pending is not None:
        raise ConflictError("An invitation for this email is already pending")

    invitation = BrandInvitation(
        brand_id=brand.id, email=email, role=role.value, invited_by=actor.id
    )
    db.add(invitation)
    db.flush()
    activity.record(
        db,
        brand_id=brand.id,
        actor_id=actor.id,
        action="invitation.created",
        entity_type="invitation",
        entity_id=invitation.id,
        metadata={"email": email, "role": role.value},
    )
    return InviteResult(
        attached_existing_user=False,
        invitation=InvitationResponse.model_validate(invitation),
    )


def revoke_invitation(db: Session, brand: Brand, actor: User, invitation_id: uuid.UUID) -> None:
    invitation = db.get(BrandInvitation, invitation_id)
    if (
        invitation is None
        or invitation.brand_id != brand.id
        or invitation.status != InvitationStatus.PENDING.value
    ):
        raise NotFoundError("Invitation not found")
    invitation.status = InvitationStatus.REVOKED.value
    activity.record(
        db,
        brand_id=brand.id,
        actor_id=actor.id,
        action="invitation.revoked",
        entity_type="invitation",
        entity_id=invitation.id,
    )


def _admin_count(db: Session, brand_id: uuid.UUID) -> int:
    return db.scalar(
        select(func.count())
        .select_from(BrandMember)
        .where(
            BrandMember.brand_id == brand_id,
            BrandMember.role == BrandRole.ADMIN.value,
        )
    )


def _get_member_or_404(db: Session, brand_id: uuid.UUID, user_id: uuid.UUID) -> BrandMember:
    member = db.get(BrandMember, (brand_id, user_id))
    if member is None:
        raise NotFoundError("Member not found")
    return member


def change_role(
    db: Session, brand: Brand, actor: User, user_id: uuid.UUID, new_role: BrandRole
) -> MemberResponse:
    member = _get_member_or_404(db, brand.id, user_id)
    if member.role == new_role.value:
        return _member_response(member, db.get(User, user_id))

    # The last admin cannot be demoted (AC-BRAND-3).
    if member.role == BrandRole.ADMIN.value and _admin_count(db, brand.id) == 1:
        raise ConflictError("A brand must keep at least one admin")

    old_role = member.role
    member.role = new_role.value
    activity.record(
        db,
        brand_id=brand.id,
        actor_id=actor.id,
        action="member.role_changed",
        entity_type="user",
        entity_id=user_id,
        metadata={"from": old_role, "to": new_role.value},
    )
    return _member_response(member, db.get(User, user_id))


def remove_member(db: Session, brand: Brand, actor: User, user_id: uuid.UUID) -> None:
    member = _get_member_or_404(db, brand.id, user_id)

    # The last admin cannot leave or be removed (AC-BRAND-3).
    if member.role == BrandRole.ADMIN.value and _admin_count(db, brand.id) == 1:
        raise ConflictError("A brand must keep at least one admin")

    db.delete(member)
    activity.record(
        db,
        brand_id=brand.id,
        actor_id=actor.id,
        action="member.removed",
        entity_type="user",
        entity_id=user_id,
    )


def accept_pending_invitations(db: Session, user: User) -> None:
    """On signup (FR-BRAND-4): attach the new account to every brand that
    invited this email while it had no account yet."""
    invitations = db.scalars(
        select(BrandInvitation).where(
            BrandInvitation.email == user.email,
            BrandInvitation.status == InvitationStatus.PENDING.value,
        )
    ).all()
    for invitation in invitations:
        invitation.status = InvitationStatus.ACCEPTED.value
        _add_member(
            db, invitation.brand_id, user, BrandRole(invitation.role), invitation.invited_by
        )
