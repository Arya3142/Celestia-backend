"""Health endpoint for Cloud Run readiness/liveness checks."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status

from app.core.config import Settings, get_settings
from app.database.connection import check_db_connectivity
from app.schemas.common import success_response

router = APIRouter(tags=["Health"])


@router.get("/health")
def health_check(response: Response, settings: Settings = Depends(get_settings)) -> dict:
    db_ok = check_db_connectivity()
    if not db_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return success_response(
        {
            "status": "healthy" if db_ok else "degraded",
            "service": settings.APP_NAME,
            "tagline": settings.APP_TAGLINE,
            "version": settings.APP_VERSION,
            "database": "connected" if db_ok else "unavailable",
        },
        source="Celestia API",
    )
