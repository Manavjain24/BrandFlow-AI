from pydantic_settings import BaseSettings, SettingsConfigDict

_DEV_JWT_SECRET = "dev-only-secret-change-me-not-for-production-use"


class Settings(BaseSettings):
    """Application configuration, loaded from environment variables (SEC-7).

    Every field is documented in api/.env.example.
    """

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    environment: str = "development"
    database_url: str = "sqlite:///./dev.db"
    cors_origins: str = "http://localhost:3000"
    # Public URL of the web app — used to build password-reset links.
    frontend_url: str = "http://localhost:3000"

    # Auth (SEC-2)
    jwt_secret: str = _DEV_JWT_SECRET
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 14
    password_reset_expire_minutes: int = 30
    refresh_cookie_name: str = "brandflow_refresh"
    # Non-sensitive marker cookie (path=/) so the Next.js middleware can do
    # UX-level redirects; authorization truth always lives on the API.
    session_marker_cookie_name: str = "brandflow_session"

    # SEC-3 — disabled only inside unit tests that aren't exercising limits.
    rate_limit_enabled: bool = True

    # Media storage (FR-CONT-5, SEC-8). Local disk in development; the
    # Supabase adapter replaces it at deployment (same StoragePort).
    media_root: str = "./media"
    media_token_expire_minutes: int = 15

    # AI brand review (FR-AI-*). "heuristic" (default) is deterministic and
    # needs no external API; "claude" uses the Anthropic API and requires
    # ANTHROPIC_API_KEY. Unknown values fall back to the heuristic.
    ai_provider: str = "heuristic"

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    def validate_production_secrets(self) -> None:
        """Fail fast on unsafe production configuration (SEC-7).

        Both cases are silent-footgun defaults: the dev JWT secret would make
        every token forgeable, and the SQLite fallback would put the database
        on the host's ephemeral disk — wiped on every redeploy.
        """
        if not self.is_production:
            return
        if self.jwt_secret == _DEV_JWT_SECRET:
            raise RuntimeError("JWT_SECRET must be set to a strong value in production")
        if self.database_url.startswith("sqlite"):
            raise RuntimeError(
                "DATABASE_URL points at SQLite in production — set the PostgreSQL "
                "connection string (data on ephemeral disk is lost on redeploy)"
            )


settings = Settings()
settings.validate_production_secrets()
