"""Service layer for the curated, expandable NASA mission catalogue."""

from __future__ import annotations

from app.core.exceptions import NotFoundError
from app.repositories.catalog_repository import CatalogRepository
from app.schemas.mission import MissionSchema

CATALOGUE_COMPLETENESS_NOTE = (
    "Curated, expandable catalogue of verified NASA missions linked to official NASA pages. "
    "It does not claim to include every historical or planned NASA mission."
)


class MissionService:
    def __init__(self, repo: CatalogRepository) -> None:
        self.repo = repo

    def list_missions(
        self,
        *,
        search: str | None = None,
        destination: str | None = None,
        status: str | None = None,
        mission_type: str | None = None,
        sort: str = "launch_date_desc",
        page: int = 1,
        limit: int = 20,
    ) -> tuple[list[dict], int]:
        rows, total = self.repo.search_missions(
            search=search,
            destination=destination,
            status=status,
            mission_type=mission_type,
            sort=sort,
            page=page,
            limit=limit,
        )
        return [MissionSchema.model_validate(r).model_dump(mode="json") for r in rows], total

    def get_mission(self, mission_id: str) -> dict:
        mission = self.repo.get_mission(mission_id)
        if mission is None:
            raise NotFoundError(f"Mission '{mission_id}' was not found.")
        return MissionSchema.model_validate(mission).model_dump(mode="json")
