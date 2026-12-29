"""Anonymous guest session status and revocation routes (HttpOnly cookies only)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import (
    clear_session_cookie,
    enforce_origin_for_cookie_mutation,
    set_session_cookie,
)
from app.core.config import Settings, get_settings
from app.database.connection import get_db
from app.schemas.common import success_response
from app.services.session_service import GuestSessionService

router = APIRouter(prefix="/session", tags=["Guest Sessions"])


@router.get("")
def get_session_status(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Report whether the caller has an active HttpOnly guest session without exposing secrets."""
    token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    service = GuestSessionService(db, settings)
    active = service.get_active_session(token)
    if active is None:
        return success_response({"authenticated": False, "expires_at": None}, source="Celestia Session Service")
    return success_response(
        {
            "authenticated": True,
            "session_id": active.id,
            "created_at": active.created_at.isoformat(),
            "expires_at": active.expires_at.isoformat(),
        },
        source="Celestia Session Service",
    )


@router.post("")
def issue_guest_session(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Issue a new persistent HttpOnly guest session cookie (no personal data collected)."""
    enforce_origin_for_cookie_mutation(request, settings)
    service = GuestSessionService(db, settings)
    raw_token, created = service.create_session()
    set_session_cookie(response, raw_token, settings)
    return success_response(
        {
            "authenticated": True,
            "session_id": created.id,
            "expires_at": created.expires_at.isoformat(),
        },
        source="Celestia Session Service",
    )


@router.post("/revoke")
def revoke_guest_session(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Revoke the caller's current guest session server-side and clear the HttpOnly cookie."""
    enforce_origin_for_cookie_mutation(request, settings)
    token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    service = GuestSessionService(db, settings)
    revoked = service.revoke_session(token)
    clear_session_cookie(response, settings)
    return success_response(
        {"revoked": revoked, "authenticated": False},
        source="Celestia Session Service",
    )
