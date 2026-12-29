"""Mission simulation API routes using persistent HttpOnly guest sessions."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.orm import Session

from app.api.deps import require_guest_session, resolve_or_issue_guest_session
from app.database.connection import get_db
from app.repositories.activity_repository import ActivityRepository
from app.schemas.common import success_response
from app.schemas.simulation import (
    SimulationCreateRequest,
    SimulationEventSchema,
    SimulationResponse,
)
from app.services.simulation_service import (
    EDUCATIONAL_DISCLAIMER,
    SimulationService,
    list_supported_destinations,
)

router = APIRouter(prefix="/simulations", tags=["Simulations"])


def _serialize_simulation(sim) -> dict:
    events = [
        SimulationEventSchema(
            sequence_order=ev.sequence_order,
            phase=ev.phase,
            event_title=ev.event_title,
            severity=ev.severity,
            outcome_note=ev.outcome_note,
            energy_delta=ev.energy_delta,
            score_delta=ev.score_delta,
        )
        for ev in sim.events
    ]
    return SimulationResponse(
        simulation_id=sim.id,
        mission_name=sim.mission_name,
        destination=sim.destination_id,
        spacecraft=sim.spacecraft_id,
        power_system=sim.power_system_id,
        comms_system=sim.comms_system_id,
        budget_total=sim.budget_total,
        budget_used=sim.budget_used,
        budget_remaining=sim.budget_total - sim.budget_used,
        outcome=sim.outcome,
        score=sim.score,
        summary_explanation=sim.summary_explanation,
        resource_summary=sim.resource_summary_json,
        events=events,
        recommendations=sim.recommendations_json,
        educational_disclaimer=EDUCATIONAL_DISCLAIMER,
        created_at=sim.created_at,
    ).model_dump(mode="json")


@router.get("/destinations")
def get_supported_destinations() -> dict:
    """Return canonical list of all 14 supported destinations (8 planets, 5 dwarf planets, Moon)."""
    return success_response(
        list_supported_destinations(),
        source="NASA NSSDCA Planetary Fact Sheet & NASA Science",
        source_url="https://nssdc.gsfc.nasa.gov/planetary/factsheet/",
        verification_status="verified",
        catalogue_note="Distances are verified mean solar distances (AU); simulation rules are educational abstractions.",
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def create_simulation(
    payload: SimulationCreateRequest,
    owner_hash: str = Depends(resolve_or_issue_guest_session),
    db: Session = Depends(get_db),
) -> dict:
    service = SimulationService(ActivityRepository(db))
    sim = service.run_simulation(request=payload, owner_session_hash=owner_hash)

    return success_response(
        _serialize_simulation(sim),
        source="Celestia Educational Simulation Engine",
        catalogue_note=EDUCATIONAL_DISCLAIMER,
    )


@router.get("/{id}")
def get_simulation(
    id: str = Path(..., min_length=8, max_length=64, pattern=r"^[a-zA-Z0-9-]+$"),
    owner_hash: str = Depends(require_guest_session),
    db: Session = Depends(get_db),
) -> dict:
    service = SimulationService(ActivityRepository(db))
    sim = service.get_simulation(id, owner_hash)
    return success_response(
        _serialize_simulation(sim),
        source="Celestia Educational Simulation Engine",
        catalogue_note=EDUCATIONAL_DISCLAIMER,
    )
