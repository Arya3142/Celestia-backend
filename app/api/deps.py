"""Shared FastAPI dependencies for guest session ownership and service wiring."""

from __future__ import annotations

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import ForbiddenError
from app.core.security import (
    SESSION_HEADER_NAME,
    generate_guest_session_token,
    verify_guest_session_token,
)
from app.database.connection import get_db
from app.services.nasa_service import NasaService


def get_nasa_service(request: Request) -> NasaService:
    return request.app.state.nasa_service


def resolve_or_issue_guest_session(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> tuple[str, str | None]:
    """Validate an incoming guest ownership token or issue a new one on write endpoints.

    Returns (session_hash, newly_issued_token_or_None).
    """
    incoming = request.headers.get(SESSION_HEADER_NAME)
    if incoming:
        verified_hash = verify_guest_session_token(incoming.strip(), settings.SESSION_SIGNING_SECRET)
        if verified_hash is None:
            raise ForbiddenError("Invalid guest session token.")
        return verified_hash, None

    raw_token, token_hash = generate_guest_session_token(settings.SESSION_SIGNING_SECRET)
    return token_hash, raw_token


def require_guest_session(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> str:
    """Require a valid guest ownership token for reading/deleting saved records."""
    incoming = request.headers.get(SESSION_HEADER_NAME)
    if not incoming:
        raise ForbiddenError(
            f"Missing '{SESSION_HEADER_NAME}' header required to access this saved record."
        )
    verified_hash = verify_guest_session_token(incoming.strip(), settings.SESSION_SIGNING_SECRET)
    if verified_hash is None:
        raise ForbiddenError("Invalid guest session token.")
    return verified_hash


def get_db_session(db: Session = Depends(get_db)) -> Session:
    return db
