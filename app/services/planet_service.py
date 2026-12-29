"""Service layer for planets and dwarf planets."""

from __future__ import annotations

from app.core.exceptions import NotFoundError
from app.repositories.catalog_repository import CatalogRepository
from app.schemas.planet import (
    DwarfPlanetSchema,
    PlanetDetail,
    PlanetSummary,
    RelatedMissionSummary,
)


class PlanetService:
    def __init__(self, repo: CatalogRepository) -> None:
        self.repo = repo

    def list_planets(self) -> list[dict]:
        rows = self.repo.list_planets()
        return [PlanetSummary.model_validate(row).model_dump(mode="json") for row in rows]

    def get_planet(self, planet_id: str) -> dict:
        planet = self.repo.get_planet(planet_id)
        if planet is None:
            raise NotFoundError(f"Planet '{planet_id}' was not found.")
        related_missions = self.repo.list_missions_for_destination(planet.id)
        detail = PlanetDetail.model_validate(planet)
        detail.related_missions = [
            RelatedMissionSummary(
                id=m.id,
                name=m.name,
                status=m.status,
                mission_type=m.mission_type,
                source_url=m.source_url,
            )
            for m in related_missions
        ]
        return detail.model_dump(mode="json")

    def list_dwarf_planets(self) -> list[dict]:
        rows = self.repo.list_dwarf_planets()
        return [DwarfPlanetSchema.model_validate(row).model_dump(mode="json") for row in rows]
