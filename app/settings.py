"""Application settings and configuration."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import quote

from pydantic import BaseModel, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Ships in this repository and in .env.example, so it is public knowledge.
_DEFAULT_JWT_SECRET = "change-me-in-production-with-a-32-byte-secret"


class AppSettings(BaseModel):
    """Application settings."""

    app_name: str = Field(default="App Name", description="Application name")
    app_version: str = Field(default="0.1.0", description="Application version")
    host: str = Field(default="", description="Application host URL")
    debug: bool = Field(default=False, description="Enable debug mode")


class LoggingSettings(BaseModel):
    """Logging settings."""

    log_level: str = Field(
        default="INFO",
        description="Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)",
    )


class SentrySettings(BaseModel):
    """Sentry / GlitchTip settings."""

    dsn: str = Field(default="", description="Sentry/GlitchTip DSN; empty disables")
    environment: str = Field(default="prod", description="environment tag")
    traces_sample_rate: float = Field(
        default=0.0, description="0..1 — fraction of transactions sent"
    )
    release: str = Field(default="", description="release identifier (empty → unset)")


class DatabaseSettings(BaseModel):
    """Database settings."""

    host: str = Field(default="localhost", description="Database host")
    port: int = Field(default=5432, description="Database port")
    base: str = Field(default="db", description="Database name")
    user: str = Field(default="postgres", description="Database user")
    password: str = Field(default="postgres", description="Database password")
    echo: bool = Field(default=False, description="SQLAlchemy echo SQL queries")
    pool_size: int = Field(default=20, description="Database connection pool size")
    max_overflow: int = Field(default=40, description="Max overflow connections")

    @property
    def url(self) -> str:
        """Get database URL for SQLAlchemy.

        The password is percent-quoted: an unescaped ``@`` or ``/`` in it
        would otherwise break URL parsing with an unhelpful error.
        """
        password = quote(self.password, safe="")
        return f"postgresql+asyncpg://{self.user}:{password}@{self.host}:{self.port}/{self.base}"


class ValkeySettings(BaseModel):
    """Valkey/Redis settings."""

    host: str = Field(default="localhost", description="Valkey host")
    port: int = Field(default=6379, description="Valkey port")
    user: str = Field(default="", description="Valkey username")
    password: str = Field(default="", description="Valkey password")
    db: int = Field(default=0, description="Valkey database number")
    tls: bool = Field(default=False, description="Enable TLS (rediss://)")
    decode_responses: bool = Field(default=True, description="Decode responses to strings")


class ModulesSettings(BaseModel):
    """Which pluggable modules are active."""

    enabled: list[str] = Field(
        default_factory=lambda: ["audio"],
        description="Names of modules under app.modules to activate",
    )


class JWTSettings(BaseModel):
    """JWT authentication settings."""

    secret_key: str = Field(
        default=_DEFAULT_JWT_SECRET,
        description="JWT secret key; HS256 wants at least 32 bytes",
    )
    algorithm: str = Field(default="HS256", description="JWT signing algorithm")
    access_token_expire_minutes: int = Field(
        default=15, description="Access token lifetime in minutes"
    )
    refresh_token_expire_days: int = Field(default=30, description="Refresh token lifetime in days")
    refresh_token_redis_prefix: str = Field(
        default="refresh_token:", description="Redis key prefix for refresh tokens"
    )
    login_max_attempts: int = Field(
        default=10, description="Login attempts allowed per identifier per window"
    )
    login_window_seconds: int = Field(
        default=300, description="Length of the login rate-limit window in seconds"
    )
    password_hash_rounds: int = Field(
        default=12, description="bcrypt cost factor; higher is slower and stronger"
    )


class Settings(BaseSettings):
    """Application settings."""

    model_config = SettingsConfigDict(
        env_nested_delimiter="__",
        extra="ignore",
    )

    vosk_model_path: Path = Path("models/vosk-model-small-ru-0.22")
    app: AppSettings = AppSettings()
    logging: LoggingSettings = LoggingSettings()
    sentry: SentrySettings = SentrySettings()
    database: DatabaseSettings = DatabaseSettings()
    valkey: ValkeySettings = ValkeySettings()
    modules: ModulesSettings = ModulesSettings()
    jwt: JWTSettings = JWTSettings()

    @model_validator(mode="after")
    def _refuse_the_default_secret_outside_debug(self) -> Settings:
        """Refuse to start in production with the template's own JWT secret.

        The default lives in this repository and in .env.example, so anyone
        with a copy of the template could forge tokens for a project that
        never changed it.
        """
        if not self.app.debug and self.jwt.secret_key == _DEFAULT_JWT_SECRET:
            raise ValueError(
                "JWT__SECRET_KEY is still the template default. Set a real secret, "
                "or run with APP__DEBUG=True for local development."
            )
        return self
