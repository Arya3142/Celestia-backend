"""Database repositories for read-only catalog data (planets, dwarf planets, missions)."""

from __future__ import annotations

from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session

from app.models import DwarfPlanet, Mission, MissionDestination, Planet


class CatalogRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_planets(self) -> list[Planet]:
        stmt = select(Planet).order_by(asc(Planet.order_from_sun))
        return list(self.db.scalars(stmt).all())

    def get_planet(self, planet_id: str) -> Planet | None:
        stmt = select(Planet).where(func.lower(Planet.id) == planet_id.lower())
        return self.db.scalar(stmt)

    def list_dwarf_planets(self) -> list[DwarfPlanet]:
        stmt = select(DwarfPlanet).order_by(asc(DwarfPlanet.semi_major_axis_au))
        return list(self.db.scalars(stmt).all())

    def list_missions_for_destination(self, destination_id: str) -> list[Mission]:
        stmt = (
            select(Mission)
            .join(MissionDestination, Mission.id == MissionDestination.mission_id)
            .where(func.lower(MissionDestination.destination_id) == destination_id.lower())
            .order_by(asc(Mission.launch_date).nulls_last(), asc(Mission.name))
        )
        return list(self.db.scalars(stmt).unique().all())

    def get_mission(self, mission_id: str) -> Mission | None:
        stmt = select(Mission).where(func.lower(Mission.id) == mission_id.lower())
        return self.db.scalar(stmt)

    def search_missions(
        self,
        *,
        search: str | None = None,
        destination: str | None = None,
        status: str | None = None,
        mission_type: str | None = None,
        sort: str = "launch_date_desc",
        page: int = 1,
        limit: int = 20,
    ) -> tuple[list[Mission], int]:
        stmt = select(Mission)
        count_stmt = select(func.count(func.distinct(Mission.id))).select_from(Mission)

        if destination:
            dest_lower = destination.strip().lower()
            stmt = stmt.join(MissionDestination, Mission.id == MissionDestination.mission_id)
            count_stmt = count_stmt.join(
                MissionDestination, Mission.id == MissionDestination.mission_id
            )
            dest_filter = or_(
                func.lower(MissionDestination.destination_id) == dest_lower,
                func.lower(MissionDestination.destination_name).like(f"%{dest_lower}%"),
            )
            stmt = stmt.where(dest_filter)
            count_stmt = count_stmt.where(dest_filter)

        if status:
            status_filter = func.lower(Mission.status) == status.strip().lower()
            stmt = stmt.where(status_filter)
            count_stmt = count_stmt.where(status_filter)

        if mission_type:
            type_lower = mission_type.strip().lower()
            type_filter = func.lower(Mission.mission_type) == type_lower
            stmt = stmt.where(type_filter)
            count_stmt = count_stmt.where(type_filter)

        if search:
            term = f"%{search.strip().lower()}%"
            search_filter = or_(
                func.lower(Mission.name).like(term),
                func.lower(Mission.description).like(term),
                func.lower(func.coalesce(Mission.spacecraft, "")).like(term),
            )
            stmt = stmt.where(search_filter)
            count_stmt = count_stmt.where(search_filter)

        total = int(self.db.scalar(count_stmt) or 0)

        sort_map = {
            "name_asc": asc(Mission.name),
            "name_desc": desc(Mission.name),
            "launch_date_asc": asc(Mission.launch_date).nulls_last(),
            "launch_date_desc": desc(Mission.launch_date).nulls_last(),
            "status_asc": asc(Mission.status),
        }
        order_expr = sort_map.get(sort, desc(Mission.launch_date).nulls_last())

        stmt = stmt.distinct().order_by(order_expr, asc(Mission.name))
        stmt = stmt.offset((page - 1) * limit).limit(limit)

        rows = list(self.db.scalars(stmt).unique().all())
        return rows, total
