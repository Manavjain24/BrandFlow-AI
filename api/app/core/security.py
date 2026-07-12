"""Password hashing and token primitives (SEC-1, SEC-2).

bcrypt is used directly (passlib is unmaintained and incompatible with
bcrypt >= 4.1). bcrypt truncates at 72 bytes, so schemas cap password
length at 72 characters and this module enforces the same invariant.
"""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.core.settings import settings

ACCESS_TOKEN_TYPE = "access"

PASSWORD_MAX_BYTES = 72


def hash_password(password: str) -> str:
    raw = password.encode("utf-8")
    if len(raw) > PASSWORD_MAX_BYTES:
        raise ValueError("password exceeds bcrypt's 72-byte limit")
    return bcrypt.hashpw(raw, bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(user_id: uuid.UUID) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "type": ACCESS_TOKEN_TYPE,
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_access_token(token: str) -> uuid.UUID | None:
    """Return the user id for a valid access token, else None."""
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except jwt.InvalidTokenError:
        return None
    if payload.get("type") != ACCESS_TOKEN_TYPE:
        return None
    try:
        return uuid.UUID(payload["sub"])
    except (KeyError, ValueError):
        return None


def generate_opaque_token() -> str:
    """Random secret for refresh / password-reset tokens (sent to the client)."""
    return secrets.token_urlsafe(48)


def hash_opaque_token(token: str) -> str:
    """Deterministic hash for at-rest storage (SEC-2: tokens stored hashed)."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
