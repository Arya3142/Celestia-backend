"""NASA mission catalogue API routes."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.repositories.catalog_repository import CatalogRepository
from app.schemas.common import build_pagination_meta, success_response
from app.services.mission_service import CATALOGUE_COMPLETENESS_NOTE, MissionService

router = APIRouter(tags=["Missions"])


@router.get("/missions")
def list_missions(
    search: str | None = Query(default=None, max_length=120),
    destination: str | None = Query(default=None, max_length=80),
    status: str | None = Query(default=None, max_length=40),
    type: str | None = Query(default=None, max_length=80),
    sort: Literal[
        "launch_date_desc",
        "launch_date_asc",
        "name_asc",
        "name_desc",
        "status_asc",
    ] = "launch_date_desc",
    page: int = Query(default=1, ge=1, le=500),
    limit: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
) -> dict:
    service = MissionService(CatalogRepository(db))
    items, total = service.list_missions(
        search=search,
        destination=destination,
        status=status,
        mission_type=type,
        sort=sort,
        page=page,
        limit=limit,
    )
    meta = build_pagination_meta(
        source="NASA Missions Directory (Curated Catalogue)",
        source_url="https://www.nasa.gov/missions/",
        data_type="verified_catalogue",
        catalogue_note=CATALOGUE_COMPLETENESS_NOTE,
        page=page,
        limit=limit,
        total=total,
    )
    return {
        "success": True,
        "data": items,
        "meta": meta.model_dump(exclude_none=True),
    }


@router.get("/missions/{id}")
def get_mission(
    id: str = Path(..., min_length=2, max_length=80, pattern=r"^[a-zA-Z0-9-]+$"),
    db: Session = Depends(get_db),
) -> dict:
    service = MissionService(CatalogRepository(db))
    mission = service.get_mission(id)
    return success_response(
        mission,
        source=mission["source_name"],
        source_url=mission["source_url"],
        last_updated=mission["last_verified_at"],
        verification_status=mission["verification_status"],
        data_type="verified_catalogue",
        catalogue_note=CATALOGUE_COMPLETENESS_NOTE,
    )
