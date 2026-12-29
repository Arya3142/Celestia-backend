"""Security utilities: opaque session tokens, URL validation, CSRF origin checks, and headers."""

from __future__ import annotations

import hashlib
import re
import secrets
from urllib.parse import urlparse

from app.core.config import Settings

DEFAULT_SESSION_COOKIE_NAME = "celestia_session"
_ALLOWED_URL_SCHEMES = frozenset({"https", "http"})
_OPAQUE_TOKEN_PATTERN = re.compile(r"^[A-Za-z0-9_-]{32,128}$")


def generate_opaque_session_token() -> tuple[str, str]:
    """Generate a cryptographically random opaque session token and its SHA-256 hash.

    The raw token is stored strictly in an HttpOnly cookie (never in JSON bodies
    or localStorage); only its SHA-256 hash is persisted in PostgreSQL.
    """
    raw_token = secrets.token_urlsafe(32)
    return raw_token, hash_session_token(raw_token)


def is_valid_opaque_token_format(token: str | None) -> bool:
    """Validate opaque session token shape before hitting the database."""
    return bool(token and _OPAQUE_TOKEN_PATTERN.match(token))


def hash_session_token(token: str) -> str:
    """Return a deterministic SHA-256 hex digest of a session token."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def is_allowed_origin(origin: str | None, allowed_origins: list[str]) -> bool:
    """Verify Origin matches the explicit CORS allowlist (CSRF protection for cookie writes)."""
    if not origin:
        return True
    normalized = origin.strip().rstrip("/")
    return normalized in {o.rstrip("/") for o in allowed_origins}


def is_safe_external_url(url: str | None) -> bool:
    """Verify an external reference or media URL uses http/https without control characters."""
    if not url or len(url) > 2048:
        return False
    if any(ch in url for ch in ("\r", "\n", "\x00")):
        return False
    parsed = urlparse(url.strip())
    return parsed.scheme in _ALLOWED_URL_SCHEMES and bool(parsed.netloc)


def build_security_headers(settings: Settings, path: str) -> dict[str, str]:
    """Return hardened HTTP response headers appropriate for API and dev docs responses."""
    headers: dict[str, str] = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
        "Cross-Origin-Resource-Policy": "cross-origin",
    }

    # Keep strict default-src 'none' CSP on all API routes; relax only for dev Swagger/ReDoc UI
    if not settings.is_production and path.startswith(("/docs", "/redoc")):
        headers["Content-Security-Policy"] = "frame-ancestors 'none'"
    else:
        headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"

    if settings.is_production:
        headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

    # Prevent caching of personalized, session, or mutable API responses
    if path.startswith(("/api/results", "/api/simulations", "/api/session", "/api/games/")) and not (
        path.endswith("/questions") or path.endswith("/destinations")
    ):
        headers["Cache-Control"] = "no-store"
    elif path.startswith("/api/nasa/"):
        headers["Cache-Control"] = "public, max-age=300, stale-while-revalidate=60"
    elif path.startswith(("/api/planets", "/api/dwarf-planets", "/api/missions")):
        headers["Cache-Control"] = "public, max-age=1800"
    else:
        headers["Cache-Control"] = "no-cache"

    return headers


def redact_url_secrets(text: str) -> str:
    """Strip api_key, cookie tokens, or database credential substrings from log messages."""
    redacted = re.sub(r"(api_key=)[^&\s\"']+", r"\1[REDACTED]", text, flags=re.IGNORECASE)
    redacted = re.sub(
        r"(celestia_session=)[^;\s\"']+", r"\1[REDACTED]", redacted, flags=re.IGNORECASE
    )
    redacted = re.sub(
        r"(postgres(?:ql(?:\+[a-z0-9]+)?)?://[^:]+:)[^@\s]+(@)",
        r"\1[REDACTED]\2",
        redacted,
        flags=re.IGNORECASE,
    )
    return redacted
