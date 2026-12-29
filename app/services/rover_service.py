"""Educational Mars Rover Navigation validator and scorer (2D grid abstraction)."""

from __future__ import annotations

from typing import Any

from app.core.exceptions import ValidationDomainError
from app.services.scoring_service import clamp_score

_MOVE_DELTAS: dict[str, tuple[int, int]] = {
    "N": (0, -1),
    "S": (0, 1),
    "E": (1, 0),
    "W": (-1, 0),
}


def evaluate_rover_traverse(level_payload: dict[str, Any], moves: list[str]) -> tuple[int, int, bool, dict[str, Any]]:
    """Simulate and score a rover move sequence on the server."""
    if not moves:
        raise ValidationDomainError("At least one rover move (N, S, E, W) is required.")

    width = int(level_payload["grid_width"])
    height = int(level_payload["grid_height"])
    start = tuple(level_payload["start"])
    goal = tuple(level_payload["goal"])
    obstacles = {tuple(o) for o in level_payload.get("obstacles", [])}
    samples = {tuple(s) for s in level_payload.get("samples", [])}
    energy_budget = int(level_payload["energy_budget"])

    x, y = start
    energy_used = 0
    collected: set[tuple[int, int]] = set()
    path: list[list[int]] = [[x, y]]
    blocked_event: str | None = None

    for step_idx, raw_move in enumerate(moves, start=1):
        move = raw_move.upper()
        if move not in _MOVE_DELTAS:
            raise ValidationDomainError(f"Invalid rover move '{raw_move}' at step {step_idx}.")
        dx, dy = _MOVE_DELTAS[move]
        nx, ny = x + dx, y + dy

        if not (0 <= nx < width and 0 <= ny < height):
            blocked_event = f"Step {step_idx} ({move}) attempted to leave the mapped terrain boundary."
            break
        if (nx, ny) in obstacles:
            blocked_event = f"Step {step_idx} ({move}) collided with an obstacle boulder at ({nx}, {ny})."
            break
        if energy_used + 1 > energy_budget:
            blocked_event = f"Rover depleted its {energy_budget}-unit energy budget before step {step_idx}."
            break

        x, y = nx, ny
        energy_used += 1
        path.append([x, y])
        if (x, y) in samples:
            collected.add((x, y))

    reached_goal = (x, y) == goal
    total_samples = len(samples)
    energy_remaining = max(0, energy_budget - energy_used)

    # Server-calculated score out of 100
    sample_score = int((len(collected) / total_samples) * 50) if total_samples > 0 else 50
    goal_score = 35 if reached_goal else 0
    efficiency_bonus = min(15, energy_remaining * 3) if reached_goal else 0
    score = clamp_score(sample_score + goal_score + efficiency_bonus, 100)
    passed = reached_goal and len(collected) == total_samples and blocked_event is None

    if passed:
        feedback = (
            f"Mission success! Collected all {total_samples} samples and reached the uplink beacon "
            f"with {energy_remaining} energy units remaining."
        )
    elif blocked_event:
        feedback = f"Traverse halted: {blocked_event} Adjust your route to avoid hazards and stay within energy limits."
    else:
        feedback = (
            f"Traverse ended at ({x}, {y}) with {len(collected)}/{total_samples} samples. "
            "Aim to collect every sample and reach the beacon before running out of energy."
        )

    return (
        score,
        100,
        passed,
        {
            "level_id": level_payload.get("level_id"),
            "final_position": [x, y],
            "goal": list(goal),
            "reached_goal": reached_goal,
            "samples_collected": [list(s) for s in sorted(collected)],
            "samples_total": total_samples,
            "energy_used": energy_used,
            "energy_remaining": energy_remaining,
            "blocked_reason": blocked_event,
            "path": path,
            "feedback": feedback,
            "abstraction_note": "Simplified 2D grid model for educational route planning.",
        },
    )
