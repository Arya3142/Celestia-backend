"""Application configuration loaded exclusively from environment variables."""

from __future__ import annotations

import secrets
from functools import lru_cache
from typing import Literal

from urllib.parse import urlparse

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_DEV_FRONTEND_ORIGINS = (
    "http://localhost:3000,"
    "http://localhost:5173,"
    "http://127.0.0.1:3000,"
    "http://127.0.0.1:5173"
)


def parse_frontend_origins(raw: str) -> list[str]:
    """Parse and normalize a comma-separated list of CORS origins."""
    origins: list[str] = []
    seen: set[str] = set()
    for part in raw.split(","):
        cleaned = part.strip().rstrip("/")
        if not cleaned or cleaned in seen:
            continue
        seen.add(cleaned)
        origins.append(cleaned)
    return origins


def validate_frontend_origins(origins: list[str], *, environment: str) -> list[str]:
    """Validate explicit CORS origins and block all wildcards (required for credentialed cookies)."""
    if not origins:
        raise ValueError("FRONTEND_ORIGINS must contain at least one explicit origin.")

    for origin in origins:
        if "*" in origin:
            raise ValueError(
                "Wildcard CORS origins are forbidden because cookie-based guest sessions require explicit origins."
            )

        parsed = urlparse(origin)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError(
                f"Invalid CORS origin '{origin}': expected http(s)://host[:port]."
            )
        if parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
            raise ValueError(
                f"Invalid CORS origin '{origin}': omit paths, queries, and fragments."
            )

    return origins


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
    APP_VERSION: str = "1.1.0"
    ENVIRONMENT: Literal["development", "staging", "production", "test"] = "development"
    DEBUG: bool = False
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    # Network & Hosting
    HOST: str = "0.0.0.0"
    PORT: int = Field(default=8080, ge=1, le=65535)
    # Primary env var for explicit CORS allowlist (comma-separated URLs, no trailing slash)
    FRONTEND_ORIGINS: str = ""
    # Deprecated alias retained solely for backward compatibility with older deployments
    ALLOWED_ORIGINS: str = ""
    ALLOWED_HOSTS: str = "localhost,127.0.0.1,testserver"
    TRUST_PROXY_HEADERS: bool = True
    # Number of trusted proxies that append to X-Forwarded-For (Cloud Run alone: 1)
    TRUSTED_PROXY_HOPS: int = Field(default=1, ge=1, le=5)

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

    # Persistent HttpOnly Guest Session Cookie Settings
    SESSION_COOKIE_NAME: str = "celestia_session"
    SESSION_COOKIE_TTL_SECONDS: int = Field(default=2592000, ge=300, le=7776000)  # 30 days default, max 90
    SESSION_COOKIE_SAMESITE: Literal["lax", "strict", "none"] | None = None
    SESSION_COOKIE_SECURE: bool | None = None
    SESSION_TOUCH_INTERVAL_SECONDS: int = Field(default=300, ge=60, le=3600)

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

    @field_validator("DATABASE_URL")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        # Supabase sometimes provides postgres:// or postgresql://; map cleanly to psycopg v3
        if value.startswith("postgres://"):
            return value.replace("postgres://", "postgresql+psycopg://", 1)
        if value.startswith("postgresql://") and "+psycopg" not in value:
            return value.replace("postgresql://", "postgresql+psycopg://", 1)
        return value

    @model_validator(mode="after")
    def resolve_and_validate_security_settings(self) -> Settings:
        raw = self.FRONTEND_ORIGINS.strip() or self.ALLOWED_ORIGINS.strip()
        if not raw:
            if self.ENVIRONMENT == "production":
                raise ValueError(
                    "FRONTEND_ORIGINS must be explicitly set when ENVIRONMENT=production."
                )
            raw = DEFAULT_DEV_FRONTEND_ORIGINS

        origins = validate_frontend_origins(
            parse_frontend_origins(raw),
            environment=self.ENVIRONMENT,
        )
        self.FRONTEND_ORIGINS = ",".join(origins)

        # Enforce cookie attributes: production defaults to Secure + SameSite=None (cross-origin HTTPS)
        if self.SESSION_COOKIE_SECURE is None:
            self.SESSION_COOKIE_SECURE = self.ENVIRONMENT in {"production", "staging"}
        if self.SESSION_COOKIE_SAMESITE is None:
            self.SESSION_COOKIE_SAMESITE = "none" if self.SESSION_COOKIE_SECURE else "lax"

        if self.ENVIRONMENT == "production" and not self.SESSION_COOKIE_SECURE:
            raise ValueError("SESSION_COOKIE_SECURE must be true when ENVIRONMENT=production.")
        if self.SESSION_COOKIE_SAMESITE == "none" and not self.SESSION_COOKIE_SECURE:
            raise ValueError("SameSite='none' requires SESSION_COOKIE_SECURE=true.")
        return self

    @property
    def cors_origins(self) -> list[str]:
        return parse_frontend_origins(self.FRONTEND_ORIGINS)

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
