# ruff: noqa: E402 — env vars must be set before app modules import settings.
import os

os.environ["RATE_LIMIT_ENABLED"] = "false"
os.environ["DATABASE_URL"] = "sqlite://"

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool


@event.listens_for(Engine, "connect")
def _enable_sqlite_fk(dbapi_connection, _record) -> None:  # noqa: ANN001
    """SQLite ignores foreign keys unless asked; enable so cascades/RESTRICT
    behave like PostgreSQL in tests."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()

import io

import app.models  # noqa: F401 — populate Base.metadata
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.services.email import get_email_provider
from app.services.storage import get_storage


class CapturingMailer:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    def send_password_reset(self, to_email: str, reset_link: str) -> None:
        self.sent.append((to_email, reset_link))


class FakeStorage:
    """In-memory StoragePort so tests never touch the disk."""

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}

    def save(self, key: str, stream) -> None:  # noqa: ANN001
        self.files[key] = stream.read()

    def open(self, key: str) -> io.BytesIO:
        return io.BytesIO(self.files[key])

    def delete(self, key: str) -> None:
        self.files.pop(key, None)


@pytest.fixture()
def db_session() -> Generator[Session]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    testing_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    session = testing_session()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def mailer() -> CapturingMailer:
    return CapturingMailer()


@pytest.fixture()
def fake_storage() -> FakeStorage:
    return FakeStorage()


@pytest.fixture()
def client(
    db_session: Session, mailer: CapturingMailer, fake_storage: FakeStorage
) -> Generator[TestClient]:
    def override_get_db() -> Generator[Session]:
        try:
            yield db_session
            db_session.commit()
        except Exception:
            db_session.rollback()
            raise

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_email_provider] = lambda: mailer
    app.dependency_overrides[get_storage] = lambda: fake_storage
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
