"""Persistent educational results API routes (owner-scoped, server-derived scores)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import require_guest_session
from app.core.exceptions import ForbiddenError, NotFoundError
from app.database.connection import get_db
from app.models import Result
from app.repositories.activity_repository import ActivityRepository
from app.schemas.common import success_response
from app.schemas.result import ResultCreateRequest, ResultResponse
from app.services.scoring_service import compute_performance_tier

router = APIRouter(prefix="/results", tags=["Results"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_result(
    payload: ResultCreateRequest,
    owner_hash: str = Depends(require_guest_session),
    db: Session = Depends(get_db),
) -> dict:
    """Persist a verified result strictly from an existing server-scored record owned by caller."""
    repo = ActivityRepository(db)

    if payload.result_type == "game":
        attempt = repo.get_attempt(payload.source_record_id)
        if attempt is None:
            raise NotFoundError("Referenced game attempt was not found.")
        if attempt.owner_session_hash != owner_hash:
            raise ForbiddenError("You do not have permission to save this game attempt.")
        existing = repo.get_result_by_attempt(attempt.id)
        if existing is not None:
            return success_response(
                ResultResponse.model_validate(existing).model_dump(mode="json"),
                source="Celestia Results Store",
            )
        game = repo.get_game(attempt.game_id)
        record = Result(
            id=str(uuid.uuid4()),
            owner_session_hash=owner_hash,
            result_type="game",
            game_attempt_id=attempt.id,
            simulation_id=None,
            reference_id=attempt.game_id,
            title=game.title if game else attempt.game_id,
            server_score=attempt.server_score,
            max_score=attempt.max_possible_score,
            performance_tier=compute_performance_tier(attempt.server_score, attempt.max_possible_score),
            summary=(
                f"Completed {game.title if game else attempt.game_id} ({attempt.difficulty}) "
                f"with a server-verified score of {attempt.server_score}/{attempt.max_possible_score}."
            ),
            details_json={
                "difficulty": attempt.difficulty,
                "passed": attempt.passed,
                "attempt_id": attempt.id,
            },
        )
    else:
        sim = repo.get_simulation(payload.source_record_id)
        if sim is None:
            raise NotFoundError("Referenced simulation was not found.")
        if sim.owner_session_hash != owner_hash:
            raise ForbiddenError("You do not have permission to save this simulation result.")
        existing = repo.get_result_by_simulation(sim.id)
        if existing is not None:
            return success_response(
                ResultResponse.model_validate(existing).model_dump(mode="json"),
                source="Celestia Results Store",
            )
        record = Result(
            id=str(uuid.uuid4()),
            owner_session_hash=owner_hash,
            result_type="simulation",
            game_attempt_id=None,
            simulation_id=sim.id,
            reference_id=sim.destination_id,
            title=sim.mission_name,
            server_score=sim.score,
            max_score=100,
            performance_tier=compute_performance_tier(sim.score, 100),
            summary=sim.summary_explanation,
            details_json={
                "outcome": sim.outcome,
                "destination": sim.destination_id,
                "simulation_id": sim.id,
                "budget_used": sim.budget_used,
                "budget_total": sim.budget_total,
            },
        )

    try:
        saved = repo.save_result(record)
    except IntegrityError:
        # A concurrent request saved the same source record first; return that one
        db.rollback()
        lookup = repo.get_result_by_attempt if payload.result_type == "game" else repo.get_result_by_simulation
        saved = lookup(payload.source_record_id)
        if saved is None:
            raise
    return success_response(
        ResultResponse.model_validate(saved).model_dump(mode="json"),
        source="Celestia Results Store",
    )


@router.get("/{id}")
def get_result(
    id: str = Path(..., min_length=8, max_length=64, pattern=r"^[a-zA-Z0-9-]+$"),
    owner_hash: str = Depends(require_guest_session),
    db: Session = Depends(get_db),
) -> dict:
    repo = ActivityRepository(db)
    record = repo.get_result(id)
    if record is None:
        raise NotFoundError(f"Result '{id}' was not found.")
    if record.owner_session_hash != owner_hash:
        raise ForbiddenError("You do not have permission to view this result.")
    return success_response(
        ResultResponse.model_validate(record).model_dump(mode="json"),
        source="Celestia Results Store",
    )


@router.delete("/{id}")
def delete_result(
    id: str = Path(..., min_length=8, max_length=64, pattern=r"^[a-zA-Z0-9-]+$"),
    owner_hash: str = Depends(require_guest_session),
    db: Session = Depends(get_db),
) -> dict:
    """Allow guests to delete their own saved result record (data retention control)."""
    repo = ActivityRepository(db)
    record = repo.get_result(id)
    if record is None:
        raise NotFoundError(f"Result '{id}' was not found.")
    if record.owner_session_hash != owner_hash:
        raise ForbiddenError("You do not have permission to delete this result.")
    repo.delete_result(record)
    return success_response(
        {"deleted": True, "id": id},
        source="Celestia Results Store",
    )
