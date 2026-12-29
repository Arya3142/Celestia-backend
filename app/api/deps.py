"""Shared FastAPI dependencies for persistent HttpOnly cookie guest sessions and NASA client."""

from __future__ import annotations

from fastapi import Depends, Request, Response
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import ForbiddenError
from app.core.security import is_allowed_origin
from app.database.connection import get_db
from app.services.nasa_service import NasaService
from app.services.session_service import GuestSessionService


def get_nasa_service(request: Request) -> NasaService:
    return request.app.state.nasa_service


def set_session_cookie(response: Response, raw_token: str, settings: Settings) -> None:
    """Attach the opaque guest session token strictly as an HttpOnly cookie."""
    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=raw_token,
        max_age=settings.SESSION_COOKIE_TTL_SECONDS,
        httponly=True,
        secure=bool(settings.SESSION_COOKIE_SECURE),
        samesite=settings.SESSION_COOKIE_SAMESITE or "lax",
        path="/",
    )


def clear_session_cookie(response: Response, settings: Settings) -> None:
    """Clear the guest session cookie on revocation/logout."""
    response.delete_cookie(
        key=settings.SESSION_COOKIE_NAME,
        httponly=True,
        secure=bool(settings.SESSION_COOKIE_SECURE),
        samesite=settings.SESSION_COOKIE_SAMESITE or "lax",
        path="/",
    )


def enforce_origin_for_cookie_mutation(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> None:
    """CSRF safeguard: verify Origin header matches explicit allowlist on state-changing routes."""
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        origin = request.headers.get("Origin")
        if origin and not is_allowed_origin(origin, settings.cors_origins):
            raise ForbiddenError("Request origin is not permitted for state-changing requests.")


def resolve_or_issue_guest_session(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> str:
    """Validate an existing HttpOnly guest session cookie or issue a new persistent one.

    Returns the session's SHA-256 token_hash for ownership binding. Never exposes the raw token.
    """
    enforce_origin_for_cookie_mutation(request, settings)
    service = GuestSessionService(db, settings)
    cookie_token = request.cookies.get(settings.SESSION_COOKIE_NAME)

    if cookie_token:
        active = service.get_active_session(cookie_token)
        if active is not None:
            return active.token_hash

    raw_token, created = service.create_session()
    set_session_cookie(response, raw_token, settings)
    return created.token_hash


def require_guest_session(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> str:
    """Require an active, unexpired, non-revoked HttpOnly guest session cookie."""
    enforce_origin_for_cookie_mutation(request, settings)
    cookie_token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if not cookie_token:
        raise ForbiddenError("Missing guest session cookie required to access this saved record.")
    service = GuestSessionService(db, settings)
    active = service.get_active_session(cookie_token)
    if active is None:
        raise ForbiddenError("Guest session is invalid, expired, or has been revoked.")
    return active.token_hash


def get_db_session(db: Session = Depends(get_db)) -> Session:
    return db
