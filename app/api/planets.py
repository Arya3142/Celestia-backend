"""Planet API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.repositories.catalog_repository import CatalogRepository
from app.schemas.common import success_response
from app.services.planet_service import PlanetService

router = APIRouter(tags=["Planets"])


@router.get("/planets")
def list_planets(db: Session = Depends(get_db)) -> dict:
    service = PlanetService(CatalogRepository(db))
    planets = service.list_planets()
    return success_response(
        planets,
        source="NASA NSSDCA Planetary Fact Sheet (Metric)",
        source_url="https://nssdc.gsfc.nasa.gov/planetary/factsheet/",
        verification_status="verified",
        data_type="verified_catalogue",
    )


@router.get("/planets/{id}")
def get_planet(
    id: str = Path(..., min_length=2, max_length=40, pattern=r"^[a-zA-Z0-9-]+$"),
    db: Session = Depends(get_db),
) -> dict:
    service = PlanetService(CatalogRepository(db))
    planet = service.get_planet(id)
    return success_response(
        planet,
        source=planet["source_name"],
        source_url=planet["source_url"],
        last_updated=planet["last_verified_at"],
        verification_status=planet["verification_status"],
        data_type="verified_catalogue",
    )
