"""Educational Deep Space Communication Rescue validator and scorer."""

from __future__ import annotations

from typing import Any

from app.core.exceptions import ValidationDomainError
from app.services.scoring_service import clamp_score


def evaluate_communication_rescue(
    scenario_payload: dict[str, Any],
    selected_packets: list[str],
    must_include: list[str] | None = None,
) -> tuple[int, int, bool, dict[str, Any]]:
    """Validate bandwidth limits, required critical telemetry, and priority score."""
    if not selected_packets:
        raise ValidationDomainError("Select at least one telemetry packet to transmit.")
    if len(set(selected_packets)) != len(selected_packets):
        raise ValidationDomainError("Duplicate telemetry packets are not allowed.")

    packets = scenario_payload.get("packets", [])
    packet_map = {p["id"]: p for p in packets}
    bandwidth_limit = int(scenario_payload["bandwidth_limit"])
    required = set(must_include or [])

    chosen: list[dict[str, Any]] = []
    for pid in selected_packets:
        if pid not in packet_map:
            raise ValidationDomainError(f"Unknown telemetry packet '{pid}'.")
        chosen.append(packet_map[pid])

    bandwidth_used = sum(int(p["size"]) for p in chosen)
    priority_achieved = sum(int(p["priority_score"]) for p in chosen)

    # Compute exact optimal feasible priority (small packet count <= 20)
    best_possible = _max_feasible_priority(packets, bandwidth_limit, required)

    missing_critical = sorted(required - set(selected_packets))
    over_bandwidth = bandwidth_used > bandwidth_limit

    if over_bandwidth:
        score = 10
        passed = False
        feedback = (
            f"Transmission dropped: selected packets require {bandwidth_used} bandwidth units, "
            f"exceeding the {bandwidth_limit}-unit relay window."
        )
    elif missing_critical:
        score = clamp_score(int((priority_achieved / max(1, best_possible)) * 45), 45)
        passed = False
        feedback = (
            "Critical spacecraft health telemetry was omitted. During limited Deep Space Network windows, "
            "fault and safety packets must always take priority."
        )
    else:
        score = clamp_score(int((priority_achieved / max(1, best_possible)) * 100), 100)
        passed = score >= 70
        feedback = (
            f"Transmitted {len(chosen)} packets using {bandwidth_used}/{bandwidth_limit} bandwidth units "
            f"(one-way light delay: ~{scenario_payload.get('one_way_light_time_minutes', 0)} min)."
        )

    return (
        score,
        100,
        passed,
        {
            "scenario_id": scenario_payload.get("scenario_id"),
            "bandwidth_limit": bandwidth_limit,
            "bandwidth_used": bandwidth_used,
            "bandwidth_remaining": bandwidth_limit - bandwidth_used,
            "priority_achieved": priority_achieved,
            "optimal_priority": best_possible,
            "missing_critical_packets": missing_critical,
            "one_way_light_time_minutes": scenario_payload.get("one_way_light_time_minutes"),
            "feedback": feedback,
            "abstraction_note": "Simplified packet prioritization model for educational use.",
        },
    )


def _max_feasible_priority(packets: list[dict[str, Any]], limit: int, required: set[str]) -> int:
    # 0/1 knapsack over packets matching required set
    req_packets = [p for p in packets if p["id"] in required]
    opt_packets = [p for p in packets if p["id"] not in required]
    req_cost = sum(int(p["size"]) for p in req_packets)
    req_val = sum(int(p["priority_score"]) for p in req_packets)
    if req_cost > limit:
        return max(1, req_val)

    cap = limit - req_cost
    dp = [0] * (cap + 1)
    for p in opt_packets:
        w = int(p["size"])
        v = int(p["priority_score"])
        for c in range(cap, w - 1, -1):
            if dp[c - w] + v > dp[c]:
                dp[c] = dp[c - w] + v
    return max(1, req_val + dp[cap])
