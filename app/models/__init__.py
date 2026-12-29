"""Export all SQLAlchemy ORM models so Alembic discovers the complete metadata."""

from app.models.dwarf_planet import DwarfPlanet
from app.models.game import Game, GameQuestion
from app.models.game_attempt import GameAttempt
from app.models.guest_session import GuestSession
from app.models.mission import Mission, MissionDestination
from app.models.planet import Planet
from app.models.result import Result
from app.models.simulation import Simulation, SimulationEvent

__all__ = [
    "Planet",
    "DwarfPlanet",
    "Mission",
    "MissionDestination",
    "Game",
    "GameQuestion",
    "GameAttempt",
    "GuestSession",
    "Simulation",
    "SimulationEvent",
    "Result",
]
