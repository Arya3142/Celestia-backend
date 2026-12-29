"""Database repository for games, attempts, simulations, and owner-scoped results."""

from __future__ import annotations

from sqlalchemy import asc, select
from sqlalchemy.orm import Session

from app.models import Game, GameAttempt, GameQuestion, Result, Simulation


class ActivityRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_games(self) -> list[Game]:
        stmt = select(Game).where(Game.is_active.is_(True)).order_by(asc(Game.display_order))
        return list(self.db.scalars(stmt).all())

    def get_game(self, game_id: str) -> Game | None:
        return self.db.get(Game, game_id)

    def list_questions(self, game_id: str, difficulty: str | None = None) -> list[GameQuestion]:
        stmt = select(GameQuestion).where(GameQuestion.game_id == game_id)
        if difficulty:
            stmt = stmt.where(GameQuestion.difficulty == difficulty.lower())
        stmt = stmt.order_by(asc(GameQuestion.difficulty), asc(GameQuestion.sequence_order))
        return list(self.db.scalars(stmt).all())

    def get_question(self, game_id: str, question_id: str) -> GameQuestion | None:
        stmt = select(GameQuestion).where(
            GameQuestion.game_id == game_id,
            GameQuestion.id == question_id,
        )
        return self.db.scalar(stmt)

    def save_attempt(self, attempt: GameAttempt) -> GameAttempt:
        self.db.add(attempt)
        self.db.commit()
        self.db.refresh(attempt)
        return attempt

    def get_attempt(self, attempt_id: str) -> GameAttempt | None:
        return self.db.get(GameAttempt, attempt_id)

    def save_simulation(self, simulation: Simulation) -> Simulation:
        self.db.add(simulation)
        self.db.commit()
        self.db.refresh(simulation)
        return simulation

    def get_simulation(self, simulation_id: str) -> Simulation | None:
        return self.db.get(Simulation, simulation_id)

    def get_result(self, result_id: str) -> Result | None:
        return self.db.get(Result, result_id)

    def get_result_by_attempt(self, attempt_id: str) -> Result | None:
        stmt = select(Result).where(Result.game_attempt_id == attempt_id)
        return self.db.scalar(stmt)

    def get_result_by_simulation(self, simulation_id: str) -> Result | None:
        stmt = select(Result).where(Result.simulation_id == simulation_id)
        return self.db.scalar(stmt)

    def save_result(self, result: Result) -> Result:
        self.db.add(result)
        self.db.commit()
        self.db.refresh(result)
        return result

    def delete_result(self, result: Result) -> None:
        self.db.delete(result)
        self.db.commit()
