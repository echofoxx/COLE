"""Runtime configuration.

Local-first / air-gap-friendly. The default DATABASE_URL targets the Postgres
service in docker-compose; set SQLITE_URL for a single-file / air-gapped run.
No settings here trigger outbound network calls.
"""
from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="COLE_", extra="ignore")

    # Classification / handling markings shown in every UI banner.
    classification: str = "UNCLASSIFIED // FOR TRAINING USE ONLY"
    data_notice: str = "SYNTHETIC / TRAINING DATA — NOT ACCREDITED"

    # Database. SQLITE_URL wins when set (air-gapped single-file mode).
    database_url: str = "postgresql+psycopg2://cole:cole@db:5432/cole"
    sqlite_url: str | None = None

    # Auth (prototype-grade). Tokens are opaque session ids kept server-side.
    session_ttl_seconds: int = 60 * 60 * 8

    # Optional Redis job scaffolding (kept behind a flag, off by default).
    enable_redis: bool = False
    redis_url: str = "redis://redis:6379/0"

    seed_on_start: bool = True

    @property
    def effective_db_url(self) -> str:
        # Env var SQLITE_URL (no prefix) is honored for air-gap convenience.
        import os

        raw = os.environ.get("SQLITE_URL") or self.sqlite_url
        if raw:
            return raw if raw.startswith("sqlite") else f"sqlite:///{raw}"
        return os.environ.get("DATABASE_URL") or self.database_url


settings = Settings()
