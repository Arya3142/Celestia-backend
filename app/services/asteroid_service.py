"""Educational Asteroid Discovery quiz and NASA NeoWs comparison helper."""

from __future__ import annotations

from typing import Any

from app.services.scoring_service import evaluate_multiple_choice


def evaluate_asteroid_quiz(
    questions: list[dict[str, Any]],
    submitted_answers: dict[str, str],
) -> tuple[int, int, bool, dict[str, Any]]:
    """Grade asteroid discovery questions grounded in official NASA NeoWs/CNEOS facts."""
    score, max_score, detail = evaluate_multiple_choice(questions, submitted_answers)
    passed = max_score > 0 and (score / max_score) >= 0.5
    detail["classification_note"] = (
        "All hazard terminology mirrors official NASA CNEOS / NeoWs definitions "
        "(MOID <= 0.05 AU and H <= 22.0). Celestia never invents hazard ratings."
    )
    return score, max_score, passed, detail


def compare_asteroids(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize verified NeoWs records for educational comparison."""
    if not records:
        return {"count": 0, "largest": None, "closest": None}
    with_size = [r for r in records if r.get("estimated_diameter_max_km") is not None]
    with_dist = [r for r in records if r.get("miss_distance_km") is not None]
    largest = max(with_size, key=lambda r: r["estimated_diameter_max_km"]) if with_size else None
    closest = min(with_dist, key=lambda r: r["miss_distance_km"]) if with_dist else None
    return {
        "count": len(records),
        "largest_by_max_diameter": largest,
        "closest_approach": closest,
    }
