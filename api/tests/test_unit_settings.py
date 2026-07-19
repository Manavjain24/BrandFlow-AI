"""Production-configuration guards (SEC-7): unsafe defaults must fail at boot."""

import pytest

from app.core.settings import _DEV_JWT_SECRET, Settings

STRONG_SECRET = "s" * 48
POSTGRES_URL = "postgresql+psycopg://user:pass@host:6543/postgres"


def test_production_refuses_dev_jwt_secret() -> None:
    settings = Settings(
        environment="production", jwt_secret=_DEV_JWT_SECRET, database_url=POSTGRES_URL
    )
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        settings.validate_production_secrets()


def test_production_refuses_sqlite() -> None:
    # Forgetting DATABASE_URL must not silently run on ephemeral disk.
    settings = Settings(
        environment="production", jwt_secret=STRONG_SECRET, database_url="sqlite:///./dev.db"
    )
    with pytest.raises(RuntimeError, match="SQLite"):
        settings.validate_production_secrets()


def test_production_accepts_proper_config() -> None:
    Settings(
        environment="production", jwt_secret=STRONG_SECRET, database_url=POSTGRES_URL
    ).validate_production_secrets()


def test_development_allows_relaxed_defaults() -> None:
    Settings(environment="development").validate_production_secrets()
