"""Authentication business logic (FR-AUTH-1/2/5/6, SEC-1/2).

Routers stay thin; every rule that matters lives here and is unit-testable.
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, UnauthorizedError
from app.core.security import (
    generate_opaque_token,
    hash_opaque_token,
    hash_password,
    verify_password,
)
from app.core.settings import settings
from app.models import PasswordResetToken, RefreshToken, User
from app.schemas.auth import SignupRequest
from app.services import member_service
from app.services.email import EmailPort


def _now() -> datetime:
    return datetime.now(UTC)


def _as_utc(value: datetime) -> datetime:
    """SQLite loses tzinfo on round-trip; normalize before comparing."""
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def signup(db: Session, data: SignupRequest) -> User:
    email = data.email.lower()
    existing = db.scalar(select(User).where(User.email == email))
    if existing:
        raise ConflictError("An account with this email already exists")

    user = User(email=email, password_hash=hash_password(data.password), name=data.name.strip())
    db.add(user)
    db.flush()
    # Brands that invited this email before the account existed (FR-BRAND-4).
    member_service.accept_pending_invitations(db, user)
    return user


def authenticate(db: Session, email: str, password: str) -> User:
    user = db.scalar(select(User).where(User.email == email.lower()))
    # Same generic error for unknown email, wrong password, or inactive user —
    # no account-existence leak (AC-AUTH-2).
    if user is None or not user.is_active or not verify_password(password, user.password_hash):
        raise UnauthorizedError("Invalid email or password")
    return user


def issue_refresh_token(db: Session, user: User, family_id: uuid.UUID | None = None) -> str:
    plaintext = generate_opaque_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_opaque_token(plaintext),
            family_id=family_id or uuid.uuid4(),
            expires_at=_now() + timedelta(days=settings.refresh_token_expire_days),
        )
    )
    db.flush()
    return plaintext


def _revoke_family(db: Session, family_id: uuid.UUID) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=_now())
    )


def rotate_refresh_token(db: Session, plaintext: str) -> tuple[User, str]:
    """Exchange a valid refresh token for a new one (SEC-2 rotation).

    Reuse of an already-rotated token means the token leaked — the entire
    family is revoked and the caller must log in again.
    """
    record = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_opaque_token(plaintext))
    )
    if record is None:
        raise UnauthorizedError("Invalid refresh token")

    if record.revoked_at is not None:
        _revoke_family(db, record.family_id)
        # The 401 below aborts the request transaction, but this revocation
        # is a security response to suspected token theft — it must survive
        # the rollback, so commit it explicitly.
        db.commit()
        raise UnauthorizedError("Refresh token reuse detected; session revoked")

    if _as_utc(record.expires_at) < _now():
        raise UnauthorizedError("Refresh token expired")

    user = db.get(User, record.user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("Account is not active")

    record.revoked_at = _now()
    new_plaintext = issue_refresh_token(db, user, family_id=record.family_id)
    return user, new_plaintext


def revoke_refresh_token(db: Session, plaintext: str) -> None:
    """Logout (FR-AUTH-6): revoke the presented token's whole family."""
    record = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_opaque_token(plaintext))
    )
    if record is not None:
        _revoke_family(db, record.family_id)


def revoke_all_user_tokens(db: Session, user_id: uuid.UUID) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=_now())
    )


def create_password_reset(db: Session, email: str, mailer: EmailPort) -> None:
    """FR-AUTH-5: behaves identically whether or not the account exists."""
    user = db.scalar(select(User).where(User.email == email.lower()))
    if user is None or not user.is_active:
        return

    plaintext = generate_opaque_token()
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=hash_opaque_token(plaintext),
            expires_at=_now() + timedelta(minutes=settings.password_reset_expire_minutes),
        )
    )
    db.flush()
    mailer.send_password_reset(
        to_email=user.email,
        reset_link=f"{settings.frontend_url}/reset-password?token={plaintext}",
    )


def reset_password(db: Session, plaintext_token: str, new_password: str) -> None:
    record = db.scalar(
        select(PasswordResetToken).where(
            PasswordResetToken.token_hash == hash_opaque_token(plaintext_token)
        )
    )
    if record is None or record.used_at is not None or _as_utc(record.expires_at) < _now():
        raise UnauthorizedError("This reset link is invalid or has expired; request a new one")

    user = db.get(User, record.user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("Account is not active")

    user.password_hash = hash_password(new_password)
    record.used_at = _now()
    # Old sessions must not survive a password reset (AC-AUTH-4).
    revoke_all_user_tokens(db, user.id)
