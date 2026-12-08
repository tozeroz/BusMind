from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_ROOT = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_ROOT.parent

# The repository-level .env is the canonical runtime configuration shared by
# backend, algorithm, data scripts, and local tools.
ENV_FILES = (
    str(PROJECT_ROOT / ".env"),
)


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables or project env files."""

    SECRET_KEY: str = "your-secret-key-here-change-in-production-1234567890"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    # Production/联调 should explicitly set a MySQL URL, for example:
    # mysql+pymysql://busmind_dev:password@127.0.0.1:13306/busmind?charset=utf8mb4
    DATABASE_URL: str = "sqlite:///./busmind.db"

    # The official MySQL schema is initialized by database/schema/init_busmind.sql.
    # Keep automatic table creation disabled in production to avoid schema drift.
    AUTO_CREATE_TABLES: bool = False
    VALIDATE_DB_SCHEMA_ON_STARTUP: bool = False

    # The transit graph snapshot is cheap to keep warm (~1 s rebuild) but the
    # first recommendation also loads ETA/load/route model artifacts.  Keep the
    # graph across long demo sessions and prewarm both in the background after
    # startup (never blocking the event loop).
    TRANSIT_GRAPH_CACHE_TTL_SECONDS: int = 1800
    WARM_TRANSIT_GRAPH_ON_STARTUP: bool = True

    model_config = SettingsConfigDict(
        env_file=ENV_FILES,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # QQ Mail SMTP settings for sending verification codes.
    # QQ_MAIL_AUTH_CODE is an SMTP authorization code (not the QQ password).
    # Obtain it from QQ Mail → Settings → Account → POP3/SMTP service.
    QQ_MAIL_HOST: str = "smtp.qq.com"
    QQ_MAIL_PORT: int = 465
    QQ_MAIL_USE_SSL: bool = True
    QQ_MAIL_TIMEOUT_SECONDS: int = 10
    QQ_MAIL_USERNAME: str = ""
    QQ_MAIL_AUTH_CODE: str = ""
    QQ_MAIL_FROM_NAME: str = "BusMind"
    EMAIL_CODE_EXPIRE_MINUTES: int = 5
    EMAIL_CODE_RESEND_SECONDS: int = 60

    # Explicit CORS allowlist. Add the deployed frontend origin through the
    # CORS_ALLOW_ORIGINS environment variable; do not use a wildcard.
    CORS_ALLOW_ORIGINS: list[str] = [
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ]

    # Optional data.gov.sg API key. Public endpoints work without a key for
    # development; a key raises the rate limit in production.
    DATA_GOV_SG_API_KEY: str = ""
    WEATHER_CACHE_TTL_SECONDS: float = 600
    WEATHER_TIMEOUT_SECONDS: float = 6


settings = Settings()
