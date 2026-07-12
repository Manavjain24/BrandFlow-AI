"""M3: schema constraint tests (database_design.md §3).

Verifies the CHECK/UNIQUE/FK guarantees the application relies on, using the
model-built in-memory schema with SQLite foreign keys enabled (conftest).
"""


import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    Brand,
    BrandInvitation,
    BrandMember,
    ContentItem,
    ContentVersion,
    MediaAttachment,
    User,
)
from app.models.content import MAX_ATTACHMENT_BYTES
from app.models.enums import (
    BrandRole,
    ContentStatus,
    ContentType,
    InvitationStatus,
)


def _user(db: Session, email: str = "owner@example.com") -> User:
    user = User(email=email, password_hash="x", name="Owner")
    db.add(user)
    db.flush()
    return user


def _brand(db: Session, owner: User) -> Brand:
    brand = Brand(
        name="Acme",
        industry="SaaS",
        target_audience="PMs",
        tone_of_voice="Confident",
        created_by=owner.id,
    )
    db.add(brand)
    db.flush()
    return brand


# ---------------------------------------------------------------- CHECK constraints

def test_trend_content_requires_expiry(db_session: Session) -> None:
    owner = _user(db_session)
    brand = _brand(db_session, owner)
    db_session.add(
        ContentItem(
            brand_id=brand.id,
            title="Hot take",
            content_type=ContentType.TREND.value,
            created_by=owner.id,
            expiry_at=None,  # violates ck_content_items_trend_requires_expiry
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_non_trend_content_allows_null_expiry(db_session: Session) -> None:
    owner = _user(db_session)
    brand = _brand(db_session, owner)
    db_session.add(
        ContentItem(
            brand_id=brand.id,
            title="Evergreen guide",
            content_type=ContentType.EVERGREEN.value,
            created_by=owner.id,
        )
    )
    db_session.flush()  # no raise


def test_invalid_brand_role_rejected(db_session: Session) -> None:
    owner = _user(db_session)
    brand = _brand(db_session, owner)
    db_session.add(BrandMember(brand_id=brand.id, user_id=owner.id, role="superadmin"))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_invalid_content_status_rejected(db_session: Session) -> None:
    owner = _user(db_session)
    brand = _brand(db_session, owner)
    db_session.add(
        ContentItem(
            brand_id=brand.id,
            title="Bad status",
            content_type=ContentType.EVERGREEN.value,
            status="launched",  # not a valid ContentStatus
            created_by=owner.id,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_media_attachment_size_limit_enforced(db_session: Session) -> None:
    owner = _user(db_session)
    brand = _brand(db_session, owner)
    content = ContentItem(
        brand_id=brand.id,
        title="With media",
        content_type=ContentType.EVERGREEN.value,
        created_by=owner.id,
    )
    db_session.add(content)
    db_session.flush()
    db_session.add(
        MediaAttachment(
            content_id=content.id,
            storage_path="brand/x.png",
            file_name="x.png",
            mime_type="image/png",
            size_bytes=MAX_ATTACHMENT_BYTES + 1,
            uploaded_by=owner.id,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


# ---------------------------------------------------------------- UNIQUE constraints

def test_version_number_unique_per_content(db_session: Session) -> None:
    owner = _user(db_session)
    brand = _brand(db_session, owner)
    content = ContentItem(
        brand_id=brand.id,
        title="Versioned",
        content_type=ContentType.EVERGREEN.value,
        created_by=owner.id,
    )
    db_session.add(content)
    db_session.flush()
    for _ in range(2):
        db_session.add(
            ContentVersion(
                content_id=content.id,
                version_number=1,
                title="v",
                body="b",
                created_by=owner.id,
            )
        )
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_pending_invitation_unique_but_revoked_reissuable(db_session: Session) -> None:
    owner = _user(db_session)
    brand = _brand(db_session, owner)

    first = BrandInvitation(
        brand_id=brand.id,
        email="invitee@example.com",
        role=BrandRole.CREATOR.value,
        invited_by=owner.id,
    )
    db_session.add(first)
    db_session.flush()

    # A second *pending* invite to the same email violates the partial index.
    # Use a savepoint so rolling back the failed insert keeps `first` alive.
    savepoint = db_session.begin_nested()
    db_session.add(
        BrandInvitation(
            brand_id=brand.id,
            email="invitee@example.com",
            role=BrandRole.MANAGER.value,
            invited_by=owner.id,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    savepoint.rollback()

    # After revoking the first, a fresh invite is allowed.
    first.status = InvitationStatus.REVOKED.value
    db_session.flush()
    db_session.add(
        BrandInvitation(
            brand_id=brand.id,
            email="invitee@example.com",
            role=BrandRole.MANAGER.value,
            invited_by=owner.id,
        )
    )
    db_session.flush()  # no raise


# ---------------------------------------------------------------- foreign keys / cascade

def test_deleting_brand_cascades_to_content(db_session: Session) -> None:
    owner = _user(db_session)
    brand = _brand(db_session, owner)
    content = ContentItem(
        brand_id=brand.id,
        title="Doomed",
        content_type=ContentType.EVERGREEN.value,
        created_by=owner.id,
    )
    db_session.add(content)
    db_session.flush()
    content_id = content.id

    db_session.delete(brand)
    db_session.flush()
    # The DB cascade removed the row; drop the session's cached copy so `get`
    # re-reads from the database.
    db_session.expire_all()

    assert db_session.get(ContentItem, content_id) is None


def test_created_by_restrict_blocks_user_delete(db_session: Session) -> None:
    owner = _user(db_session)
    brand = _brand(db_session, owner)
    assert brand.created_by == owner.id

    # RESTRICT: a user who authored a brand cannot be hard-deleted.
    db_session.delete(owner)
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_unknown_status_enum_has_seven_values() -> None:
    # Guardrails the state machine will rely on in M6.
    assert len(list(ContentStatus)) == 7
