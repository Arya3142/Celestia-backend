"""Security utilities: guest session ownership tokens, URL validation, and headers."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from urllib.parse import urlparse

from app.core.config import Settings

SESSION_HEADER_NAME = "X-Celestia-Session"
_ALLOWED_URL_SCHEMES = frozenset({"https", "http"})
_SESSION_TOKEN_PATTERN = re.compile(r"^[A-Za-z0-9._-]{24,256}$")


def generate_guest_session_token(secret: str) -> tuple[str, str]:
    """Generate a signed guest ownership token and its SHA-256 hash for storage.

    No personal information is collected; the token only proves ownership of
    guest-created game attempts, simulations, and results.
    """
    nonce = secrets.token_urlsafe(24)
    signature = hmac.new(secret.encode("utf-8"), nonce.encode("utf-8"), hashlib.sha256).hexdigest()[:24]
    raw_token = f"{nonce}.{signature}"
    return raw_token, hash_session_token(raw_token)


def verify_guest_session_token(token: str | None, secret: str) -> str | None:
    """Validate token format and HMAC signature, returning its SHA-256 hash if valid."""
    if not token or not _SESSION_TOKEN_PATTERN.match(token):
        return None
    parts = token.split(".")
    if len(parts) != 2:
        return None
    nonce, provided_sig = parts
    expected_sig = hmac.new(
        secret.encode("utf-8"), nonce.encode("utf-8"), hashlib.sha256
    ).hexdigest()[:24]
    if not hmac.compare_digest(provided_sig, expected_sig):
        return None
    return hash_session_token(token)


def hash_session_token(token: str) -> str:
    """Return a deterministic SHA-256 hex digest of a session token."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def is_safe_external_url(url: str | None) -> bool:
    """Verify an external reference or media URL uses http/https and has a valid host."""
    if not url or len(url) > 2048:
        return False
    parsed = urlparse(url)
    return parsed.scheme in _ALLOWED_URL_SCHEMES and bool(parsed.netloc)


def build_security_headers(settings: Settings, path: str) -> dict[str, str]:
    """Return hardened HTTP response headers appropriate for API responses."""
    headers: dict[str, str] = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
        "Cross-Origin-Resource-Policy": "cross-origin",
        "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    }
    if settings.is_production:
        headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

    # Swagger UI / ReDoc (disabled in production) load assets from a CDN.
    if not settings.is_production and path in ("/docs", "/redoc"):
        del headers["Content-Security-Policy"]

    # Prevent caching of personalized or mutable API responses
    if path.startswith(("/api/results", "/api/simulations", "/api/games/")) and not path.endswith("/questions"):
        headers["Cache-Control"] = "no-store"
    elif path.startswith("/api/nasa/"):
        headers["Cache-Control"] = "public, max-age=300, stale-while-revalidate=60"
    elif path.startswith(("/api/planets", "/api/dwarf-planets", "/api/missions")):
        headers["Cache-Control"] = "public, max-age=1800"
    else:
        headers["Cache-Control"] = "no-cache"

    return headers


def redact_url_secrets(text: str) -> str:
    """Strip api_key or database credential substrings from log messages."""
    redacted = re.sub(r"(api_key=)[^&\s\"']+", r"\1[REDACTED]", text, flags=re.IGNORECASE)
    redacted = re.sub(
        r"(postgres(?:ql(?:\+[a-z0-9]+)?)?://[^:]+:)[^@\s]+(@)",
        r"\1[REDACTED]\2",
        redacted,
        flags=re.IGNORECASE,
    )
    return redacted
