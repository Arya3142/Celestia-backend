"""Centralized server-side scoring helpers for games and mission simulations."""

from __future__ import annotations


def clamp_score(score: int, max_score: int = 100) -> int:
    return max(0, min(int(score), max_score))


def compute_performance_tier(score: int, max_score: int) -> str:
    if max_score <= 0:
        return "Unrated"
    ratio = score / max_score
    if ratio >= 0.90:
        return "Mission Commander"
    if ratio >= 0.75:
        return "Lead Engineer"
    if ratio >= 0.50:
        return "Flight Specialist"
    return "Cadet Explorer"


def evaluate_multiple_choice(
    questions: list[dict],
    submitted_answers: dict[str, str],
) -> tuple[int, int, dict]:
    """Grade multiple-choice answers strictly against server-held answer keys."""
    total_score = 0
    max_score = 0
    breakdown: list[dict] = []

    for q in questions:
        qid = q["id"]
        points = int(q["points"])
        max_score += points
        correct = str(q["answer_key"].get("correct_option", "")).strip().lower()
        selected = str(submitted_answers.get(qid, "")).strip().lower()
        is_correct = bool(selected) and selected == correct
        if is_correct:
            total_score += points
        breakdown.append(
            {
                "question_id": qid,
                "correct": is_correct,
                "submitted": selected or None,
                "expected": correct,
                "points_awarded": points if is_correct else 0,
                "explanation": q["explanation"],
            }
        )

    return total_score, max_score, {"questions": breakdown}
