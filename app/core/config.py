"""Application configuration loaded exclusively from environment variables."""

from __future__ import annotations

import secrets
from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Strict, validated runtime settings for the Celestia FastAPI backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # Application
    APP_NAME: str = "Celestia API"
    APP_TAGLINE: str = "Explore. Design. Simulate. Discover."
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: Literal["development", "staging", "production", "test"] = "development"
    DEBUG: bool = False
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    # Network & Hosting
    HOST: str = "0.0.0.0"
    PORT: int = Field(default=8080, ge=1, le=65535)
    ALLOWED_ORIGINS: str = "http://localhost:3000,http://localhost:5173"
    ALLOWED_HOSTS: str = "localhost,127.0.0.1,testserver"
    TRUST_PROXY_HEADERS: bool = True

    # Database (Supabase PostgreSQL connection string)
    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@localhost:5432/celestia"
    DB_POOL_SIZE: int = Field(default=5, ge=1, le=20)
    DB_MAX_OVERFLOW: int = Field(default=5, ge=0, le=20)
    DB_POOL_TIMEOUT_SECONDS: int = Field(default=15, ge=1, le=60)
    DB_POOL_RECYCLE_SECONDS: int = Field(default=1800, ge=60, le=7200)
    DB_ECHO: bool = False

    # NASA Integration (server-side only; never sent to frontend)
    NASA_API_KEY: str = "DEMO_KEY"
    NASA_TIMEOUT_SECONDS: float = Field(default=10.0, ge=1.0, le=30.0)
    NASA_MAX_RETRIES: int = Field(default=2, ge=0, le=4)
    NASA_RETRY_BACKOFF_SECONDS: float = Field(default=0.5, ge=0.1, le=5.0)
    NASA_CACHE_TTL_APOD_SECONDS: int = Field(default=3600, ge=60, le=86400)
    NASA_CACHE_TTL_IMAGES_SECONDS: int = Field(default=1800, ge=60, le=86400)
    NASA_CACHE_TTL_ASTEROIDS_SECONDS: int = Field(default=1800, ge=60, le=86400)
    NASA_CACHE_TTL_EPIC_SECONDS: int = Field(default=3600, ge=60, le=86400)
    NASA_CACHE_TTL_EONET_SECONDS: int = Field(default=900, ge=60, le=86400)
    NASA_CACHE_TTL_DONKI_SECONDS: int = Field(default=900, ge=60, le=86400)
    NASA_CACHE_MAX_ENTRIES: int = Field(default=256, ge=16, le=2048)

    # Verified Official NASA Base URLs (overridable only for testing/ops)
    NASA_APOD_URL: str = "https://api.nasa.gov/planetary/apod"
    NASA_APOD_SCIENCE_FALLBACK_URL: str = "https://science.nasa.gov/wp-json/wp/v2/apod-basic"
    NASA_IMAGES_URL: str = "https://images-api.nasa.gov/search"
    NASA_NEOWS_FEED_URL: str = "https://api.nasa.gov/neo/rest/v1/feed"
    NASA_EPIC_URL: str = "https://epic.gsfc.nasa.gov/api/natural"
    NASA_EPIC_ARCHIVE_BASE: str = "https://epic.gsfc.nasa.gov/archive/natural"
    NASA_EONET_URL: str = "https://eonet.gsfc.nasa.gov/api/v3/events"
    NASA_DONKI_BASE_URL: str = "https://ccmc.gsfc.nasa.gov/DONKI-API/get"

    # Security & Rate Limiting
    SESSION_SIGNING_SECRET: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = Field(default=60, ge=10, le=600)
    RATE_LIMIT_NASA_PER_MINUTE: int = Field(default=20, ge=5, le=200)
    RATE_LIMIT_WRITE_PER_MINUTE: int = Field(default=30, ge=5, le=300)
    MAX_REQUEST_BODY_BYTES: int = Field(default=131072, ge=1024, le=1048576)  # 128 KiB default
    DATA_RETENTION_DAYS: int = Field(default=90, ge=7, le=3650)

    # Pagination
    DEFAULT_PAGE_SIZE: int = Field(default=20, ge=1, le=100)
    MAX_PAGE_SIZE: int = Field(default=50, ge=1, le=100)

    @field_validator("DEBUG")
    @classmethod
    def forbid_debug_in_production(cls, value: bool, info) -> bool:
        if info.data.get("ENVIRONMENT") == "production" and value:
            raise ValueError("DEBUG must be false when ENVIRONMENT=production.")
        return value

    @field_validator("ALLOWED_ORIGINS")
    @classmethod
    def validate_origins(cls, value: str, info) -> str:
        origins = [o.strip() for o in value.split(",") if o.strip()]
        if not origins:
            raise ValueError("ALLOWED_ORIGINS must contain at least one explicit origin.")
        if info.data.get("ENVIRONMENT") == "production" and "*" in origins:
            raise ValueError("Wildcard CORS ('*') is forbidden in production.")
        return ",".join(origins)

    @field_validator("DATABASE_URL")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        # Supabase sometimes provides postgres:// or postgresql://; map cleanly to psycopg v3
        if value.startswith("postgres://"):
            return value.replace("postgres://", "postgresql+psycopg://", 1)
        if value.startswith("postgresql://") and "+psycopg" not in value:
            return value.replace("postgresql://", "postgresql+psycopg://", 1)
        return value

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    @property
    def trusted_hosts(self) -> list[str]:
        hosts = [h.strip() for h in self.ALLOWED_HOSTS.split(",") if h.strip()]
        return hosts or ["localhost", "127.0.0.1"]

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == "production"

    @property
    def using_demo_nasa_key(self) -> bool:
        return not self.NASA_API_KEY or self.NASA_API_KEY.upper() == "DEMO_KEY"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
