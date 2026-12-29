"""Coordinator service for all 6 Celestia educational mini-games."""

from __future__ import annotations

import uuid

from app.core.exceptions import NotFoundError, ValidationDomainError
from app.models import GameAttempt
from app.repositories.activity_repository import ActivityRepository
from app.schemas.game import GameAttemptRequest, GameQuestionPublic, GameSummary
from app.services.asteroid_service import evaluate_asteroid_quiz
from app.services.budget_service import evaluate_budget_design
from app.services.communication_service import evaluate_communication_rescue
from app.services.rover_service import evaluate_rover_traverse
from app.services.scoring_service import clamp_score, evaluate_multiple_choice


class GameService:
    def __init__(self, repo: ActivityRepository) -> None:
        self.repo = repo

    def list_games(self) -> list[dict]:
        return [GameSummary.model_validate(g).model_dump(mode="json") for g in self.repo.list_games()]

    def list_questions(self, game_id: str, difficulty: str | None = None) -> list[dict]:
        game = self.repo.get_game(game_id)
        if game is None:
            raise NotFoundError(f"Game '{game_id}' was not found.")
        rows = self.repo.list_questions(game_id, difficulty=difficulty)
        # Strictly strip answer_key via GameQuestionPublic schema
        return [GameQuestionPublic.model_validate(r).model_dump(mode="json") for r in rows]

    def submit_attempt(
        self,
        *,
        game_id: str,
        payload: GameAttemptRequest,
        owner_session_hash: str,
    ) -> GameAttempt:
        game = self.repo.get_game(game_id)
        if game is None:
            raise NotFoundError(f"Game '{game_id}' was not found.")

        questions = self.repo.list_questions(game_id, difficulty=payload.difficulty)
        if not questions:
            questions = self.repo.list_questions(game_id)
        if not questions:
            raise NotFoundError(f"No questions configured for game '{game_id}'.")

        q_dicts = [
            {
                "id": q.id,
                "prompt": q.prompt,
                "payload": q.payload,
                "answer_key": q.answer_key,
                "explanation": q.explanation,
                "points": q.points,
            }
            for q in questions
        ]
        target_q = self._select_question(q_dicts, payload.question_id)

        if game_id == "planet-identification":
            if not payload.answers:
                raise ValidationDomainError("Submit 'answers' mapping question IDs to selected option IDs.")
            score, max_score, detail = evaluate_multiple_choice(q_dicts, payload.answers)
            passed = max_score > 0 and (score / max_score) >= 0.5

        elif game_id == "mars-rover-navigation":
            if not payload.moves:
                raise ValidationDomainError("Submit 'moves' containing rover directions (N, S, E, W).")
            score, max_score, passed, detail = evaluate_rover_traverse(target_q["payload"], payload.moves)

        elif game_id == "mission-budget-challenge":
            if not payload.budget_design:
                raise ValidationDomainError("Submit 'budget_design' containing your spacecraft configuration.")
            score, max_score, passed, detail = evaluate_budget_design(
                target_q["payload"], payload.budget_design
            )

        elif game_id == "asteroid-discovery":
            if not payload.answers:
                raise ValidationDomainError("Submit 'answers' mapping question IDs to selected option IDs.")
            score, max_score, passed, detail = evaluate_asteroid_quiz(q_dicts, payload.answers)

        elif game_id == "deep-space-communication-rescue":
            if not payload.selected_packets:
                raise ValidationDomainError("Submit 'selected_packets' list of telemetry packet IDs.")
            score, max_score, passed, detail = evaluate_communication_rescue(
                target_q["payload"],
                payload.selected_packets,
                must_include=target_q["answer_key"].get("must_include", []),
            )

        elif game_id == "solar-system-mission-match":
            if not payload.matches:
                raise ValidationDomainError("Submit 'matches' mapping mission IDs to destination IDs.")
            score, max_score, passed, detail = self._evaluate_mission_match(target_q, payload.matches)

        else:
            raise ValidationDomainError(f"Unsupported game handler '{game_id}'.")

        attempt = GameAttempt(
            id=str(uuid.uuid4()),
            game_id=game_id,
            owner_session_hash=owner_session_hash,
            difficulty=payload.difficulty,
            submitted_payload=payload.model_dump(exclude_none=True),
            evaluation_detail=detail,
            server_score=clamp_score(score, max_score),
            max_possible_score=max_score,
            passed=passed,
        )
        return self.repo.save_attempt(attempt)

    @staticmethod
    def _select_question(questions: list[dict], question_id: str | None) -> dict:
        if question_id:
            for q in questions:
                if q["id"] == question_id:
                    return q
            raise NotFoundError(f"Question '{question_id}' was not found for this game.")
        return questions[0]

    @staticmethod
    def _evaluate_mission_match(question: dict, submitted_matches: dict[str, str]) -> tuple[int, int, bool, dict]:
        expected_map: dict[str, str] = question["answer_key"].get("matches", {})
        if not expected_map:
            raise ValidationDomainError("Matching question is missing an answer key.")

        correct_count = 0
        breakdown: list[dict] = []
        for mission_id, expected_dest in expected_map.items():
            chosen = str(submitted_matches.get(mission_id, "")).strip().lower()
            is_correct = chosen == expected_dest.lower()
            if is_correct:
                correct_count += 1
            breakdown.append(
                {
                    "mission_id": mission_id,
                    "submitted_destination": chosen or None,
                    "expected_destination": expected_dest,
                    "correct": is_correct,
                }
            )

        max_score = int(question.get("points", 100))
        score = clamp_score(int((correct_count / len(expected_map)) * max_score), max_score)
        passed = correct_count >= max(1, (len(expected_map) + 1) // 2)
        return (
            score,
            max_score,
            passed,
            {
                "question_id": question["id"],
                "correct_count": correct_count,
                "total_pairs": len(expected_map),
                "pairs": breakdown,
                "explanation": question["explanation"],
            },
        )
