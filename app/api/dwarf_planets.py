"""Dwarf planet API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.repositories.catalog_repository import CatalogRepository
from app.schemas.common import success_response
from app.services.planet_service import PlanetService

router = APIRouter(tags=["Dwarf Planets"])


@router.get("/dwarf-planets")
def list_dwarf_planets(db: Session = Depends(get_db)) -> dict:
    service = PlanetService(CatalogRepository(db))
    items = service.list_dwarf_planets()
    return success_response(
        items,
        source="NASA Science — Dwarf Planets",
        source_url="https://science.nasa.gov/dwarf-planets/",
        verification_status="verified",
        data_type="verified_catalogue",
    )
