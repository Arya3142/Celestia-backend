"""Educational mini-game API routes with server-side validation and HttpOnly guest sessions."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.orm import Session

from app.api.deps import require_guest_session, resolve_or_issue_guest_session
from app.core.exceptions import ForbiddenError, NotFoundError
from app.database.connection import get_db
from app.repositories.activity_repository import ActivityRepository
from app.schemas.common import success_response
from app.schemas.game import GameAttemptRequest, GameAttemptResponse
from app.services.game_service import GameService

router = APIRouter(prefix="/games", tags=["Educational Games"])


def _build_attempt_summary(attempt) -> dict:
    evaluation = attempt.evaluation_detail or {}
    explanation = evaluation.get("feedback") or evaluation.get("explanation") or ""
    if not explanation and isinstance(evaluation.get("questions"), list):
        notes = [q.get("explanation", "") for q in evaluation["questions"] if q.get("explanation")]
        explanation = " ".join(notes[:2])
    return GameAttemptResponse(
        attempt_id=attempt.id,
        game_id=attempt.game_id,
        difficulty=attempt.difficulty,
        server_score=attempt.server_score,
        max_possible_score=attempt.max_possible_score,
        passed=attempt.passed,
        attempt_status="passed" if attempt.passed else "needs_retry",
        explanation=explanation or "Attempt evaluated on the server.",
        evaluation=evaluation,
        created_at=attempt.created_at,
    ).model_dump(mode="json")


@router.get("")
def list_games(db: Session = Depends(get_db)) -> dict:
    service = GameService(ActivityRepository(db))
    return success_response(
        service.list_games(),
        source="Celestia Educational Games",
        verification_status="educational_abstraction",
    )


@router.get("/{game_id}/questions")
def get_game_questions(
    game_id: str = Path(..., min_length=2, max_length=60, pattern=r"^[a-z0-9-]+$"),
    difficulty: str | None = Query(default=None, pattern=r"^(easy|medium|hard)$"),
    db: Session = Depends(get_db),
) -> dict:
    service = GameService(ActivityRepository(db))
    questions = service.list_questions(game_id, difficulty=difficulty)
    return success_response(
        questions,
        source="Celestia Educational Games",
        verification_status="educational_abstraction",
        catalogue_note="Answer keys remain strictly on the server.",
    )


@router.post("/{game_id}/attempts", status_code=status.HTTP_201_CREATED)
def submit_game_attempt(
    payload: GameAttemptRequest,
    game_id: str = Path(..., min_length=2, max_length=60, pattern=r"^[a-z0-9-]+$"),
    owner_hash: str = Depends(resolve_or_issue_guest_session),
    db: Session = Depends(get_db),
) -> dict:
    service = GameService(ActivityRepository(db))
    attempt = service.submit_attempt(
        game_id=game_id,
        payload=payload,
        owner_session_hash=owner_hash,
    )
    return success_response(
        _build_attempt_summary(attempt),
        source="Celestia Server Scoring Engine",
        verification_status="server_verified",
    )


@router.get("/{game_id}/attempts/{attempt_id}")
def get_game_attempt(
    game_id: str = Path(..., min_length=2, max_length=60, pattern=r"^[a-z0-9-]+$"),
    attempt_id: str = Path(..., min_length=8, max_length=64, pattern=r"^[a-zA-Z0-9-]+$"),
    owner_hash: str = Depends(require_guest_session),
    db: Session = Depends(get_db),
) -> dict:
    repo = ActivityRepository(db)
    attempt = repo.get_attempt(attempt_id)
    if attempt is None or attempt.game_id != game_id:
        raise NotFoundError(f"Attempt '{attempt_id}' was not found for game '{game_id}'.")
    if attempt.owner_session_hash != owner_hash:
        raise ForbiddenError("You do not have permission to view this game attempt.")
    return success_response(
        _build_attempt_summary(attempt),
        source="Celestia Server Scoring Engine",
        verification_status="server_verified",
    )
