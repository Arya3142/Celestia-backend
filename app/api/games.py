"""Educational mini-game API routes with server-side validation and scoring."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import resolve_or_issue_guest_session
from app.core.security import SESSION_HEADER_NAME
from app.database.connection import get_db
from app.repositories.activity_repository import ActivityRepository
from app.schemas.common import success_response
from app.schemas.game import GameAttemptRequest, GameAttemptResponse
from app.services.game_service import GameService

router = APIRouter(prefix="/games", tags=["Educational Games"])


@router.get("")
def list_games(db: Session = Depends(get_db)) -> dict:
    service = GameService(ActivityRepository(db))
    return success_response(service.list_games(), source="Celestia Educational Games")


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
        catalogue_note="Answer keys remain strictly on the server.",
    )


@router.post("/{game_id}/attempts", status_code=status.HTTP_201_CREATED)
def submit_game_attempt(
    payload: GameAttemptRequest,
    response: Response,
    game_id: str = Path(..., min_length=2, max_length=60, pattern=r"^[a-z0-9-]+$"),
    session_info: tuple[str, str | None] = Depends(resolve_or_issue_guest_session),
    db: Session = Depends(get_db),
) -> dict:
    owner_hash, new_token = session_info
    service = GameService(ActivityRepository(db))
    attempt = service.submit_attempt(
        game_id=game_id,
        payload=payload,
        owner_session_hash=owner_hash,
    )
    if new_token:
        response.headers[SESSION_HEADER_NAME] = new_token

    data = GameAttemptResponse(
        attempt_id=attempt.id,
        game_id=attempt.game_id,
        difficulty=attempt.difficulty,
        server_score=attempt.server_score,
        max_possible_score=attempt.max_possible_score,
        passed=attempt.passed,
        evaluation=attempt.evaluation_detail,
        created_at=attempt.created_at,
    ).model_dump(mode="json")

    return success_response(
        data,
        source="Celestia Server Scoring Engine",
        session_token=new_token,
    )
