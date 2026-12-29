"""Idempotent database seed script for Celestia reference and game datasets.

Run via:
    python -m app.database.seed
"""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.core.logging import configure_logging, get_logger
from app.database.connection import get_session_factory
from app.models import DwarfPlanet, Game, GameQuestion, Mission, MissionDestination, Planet

logger = get_logger(__name__)
DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _parse_datetime(value: str | None) -> datetime:
    if not value:
        return datetime.now(timezone.utc)
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    return date.fromisoformat(value)


def _load_json(filename: str) -> Any:
    path = DATA_DIR / filename
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def seed_all(session: Session) -> dict[str, int]:
    """Upsert planets, dwarf planets, missions, destinations, games, and questions."""
    counts: dict[str, int] = {}

    planets_data = _load_json("planets.json")
    for item in planets_data:
        record = session.get(Planet, item["id"])
        fields = {
            **item,
            "last_verified_at": _parse_datetime(item.get("last_verified_at")),
        }
        if record is None:
            session.add(Planet(**fields))
        else:
            for key, value in fields.items():
                setattr(record, key, value)
    counts["planets"] = len(planets_data)

    dwarf_data = _load_json("dwarf_planets.json")
    for item in dwarf_data:
        record = session.get(DwarfPlanet, item["id"])
        fields = {
            **item,
            "last_verified_at": _parse_datetime(item.get("last_verified_at")),
        }
        if record is None:
            session.add(DwarfPlanet(**fields))
        else:
            for key, value in fields.items():
                setattr(record, key, value)
    counts["dwarf_planets"] = len(dwarf_data)

    missions_data = _load_json("verified_missions.json")
    for item in missions_data:
        destinations = item.get("destinations", [])
        mission_fields = {k: v for k, v in item.items() if k != "destinations"}
        mission_fields["launch_date"] = _parse_date(mission_fields.get("launch_date"))
        mission_fields["end_date"] = _parse_date(mission_fields.get("end_date"))
        mission_fields["last_verified_at"] = _parse_datetime(mission_fields.get("last_verified_at"))

        mission = session.get(Mission, item["id"])
        if mission is None:
            mission = Mission(**mission_fields)
            session.add(mission)
            session.flush()
        else:
            for key, value in mission_fields.items():
                setattr(mission, key, value)
            mission.destinations.clear()
            session.flush()

        for dest in destinations:
            mission.destinations.append(
                MissionDestination(
                    destination_id=dest["destination_id"],
                    destination_name=dest["destination_name"],
                    destination_kind=dest["destination_kind"],
                    is_primary=bool(dest.get("is_primary", True)),
                )
            )
    counts["missions"] = len(missions_data)

    game_content = _load_json("game_content.json")
    for g in game_content["games"]:
        game = session.get(Game, g["id"])
        if game is None:
            session.add(Game(**g))
        else:
            for key, value in g.items():
                setattr(game, key, value)
    session.flush()
    counts["games"] = len(game_content["games"])

    for q in game_content["questions"]:
        question = session.get(GameQuestion, q["id"])
        if question is None:
            session.add(GameQuestion(**q))
        else:
            for key, value in q.items():
                setattr(question, key, value)
    counts["game_questions"] = len(game_content["questions"])

    session.commit()
    return counts


def main() -> None:
    configure_logging()
    factory = get_session_factory()
    with factory() as session:
        try:
            counts = seed_all(session)
            logger.info("Database seeding completed", extra={"counts": counts})
        except Exception:
            session.rollback()
            logger.exception("Database seeding failed")
            raise


if __name__ == "__main__":
    main()
