"""Educational Mission Budget Challenge validator and trade-off analyzer."""

from __future__ import annotations

from typing import Any

from app.core.exceptions import ValidationDomainError
from app.services.scoring_service import clamp_score

_OUTER_DESTINATIONS = frozenset({"jupiter", "saturn", "uranus", "neptune", "pluto"})
_DEST_AU: dict[str, float] = {
    "moon": 1.0,
    "earth": 1.0,
    "venus": 0.72,
    "mars": 1.52,
    "ceres": 2.77,
    "jupiter": 5.2,
    "saturn": 9.58,
    "uranus": 19.2,
    "neptune": 30.05,
    "pluto": 39.48,
}


def evaluate_budget_design(
    scenario_payload: dict[str, Any],
    design: dict[str, Any],
) -> tuple[int, int, bool, dict[str, Any]]:
    """Validate component compatibility, fictional budget, and power margin."""
    catalog = scenario_payload["catalog"]
    budget_limit = int(scenario_payload["budget_limit"])
    destination = str(scenario_payload["target_destination"]).lower()

    sc_map = {item["id"]: item for item in catalog["spacecraft"]}
    pw_map = {item["id"]: item for item in catalog["power"]}
    cm_map = {item["id"]: item for item in catalog["comms"]}
    inst_map = {item["id"]: item for item in catalog["instruments"]}

    spacecraft_id = design.get("spacecraft_id")
    power_id = design.get("power_id")
    comms_id = design.get("comms_id")
    instrument_ids = design.get("instrument_ids") or []

    # Type checks first: lists/dicts are unhashable and would crash the lookups below
    for field, value in (("spacecraft_id", spacecraft_id), ("power_id", power_id), ("comms_id", comms_id)):
        if not isinstance(value, str):
            raise ValidationDomainError(f"'{field}' must be a string.")
    if not isinstance(instrument_ids, list) or not all(isinstance(i, str) for i in instrument_ids):
        raise ValidationDomainError("'instrument_ids' must be a list of strings.")

    if spacecraft_id not in sc_map:
        raise ValidationDomainError(f"Unknown spacecraft selection '{spacecraft_id}'.")
    if power_id not in pw_map:
        raise ValidationDomainError(f"Unknown power system selection '{power_id}'.")
    if comms_id not in cm_map:
        raise ValidationDomainError(f"Unknown communications system selection '{comms_id}'.")
    if len(instrument_ids) == 0:
        raise ValidationDomainError("Select at least one scientific instrument.")
    if len(set(instrument_ids)) != len(instrument_ids):
        raise ValidationDomainError("Duplicate instruments are not permitted.")
    for iid in instrument_ids:
        if iid not in inst_map:
            raise ValidationDomainError(f"Unknown instrument selection '{iid}'.")

    sc = sc_map[spacecraft_id]
    pw = pw_map[power_id]
    cm = cm_map[comms_id]
    insts = [inst_map[iid] for iid in instrument_ids]

    total_cost = sc["cost"] + pw["cost"] + cm["cost"] + sum(i["cost"] for i in insts)
    total_power_draw = cm["power_draw"] + sum(i["power_draw"] for i in insts)
    power_margin = pw["power_output"] - total_power_draw
    science_value = sum(i["science_value"] for i in insts)

    issues: list[str] = []
    tradeoffs: list[str] = []

    if total_cost > budget_limit:
        issues.append(f"Fictional budget exceeded: {total_cost} MC used vs {budget_limit} MC limit.")
    if len(insts) > sc["max_instruments"]:
        issues.append(
            f"{sc['name']} supports at most {sc['max_instruments']} instruments (selected {len(insts)})."
        )
    if destination not in sc.get("supported_destinations", []):
        issues.append(f"{sc['name']} is not rated for destination '{destination}'.")
    if destination in _OUTER_DESTINATIONS and not pw.get("outer_planet_capable", False):
        issues.append("Standard solar arrays are insufficient at outer solar system distances.")
    if _DEST_AU.get(destination, 1.5) > cm.get("max_range_au", 0):
        issues.append(f"{cm['name']} lacks sufficient range for {destination}.")
    if power_margin < 0:
        issues.append(
            f"Power deficit of {abs(power_margin)} units ({pw['power_output']} supplied vs {total_power_draw} required)."
        )

    if power_id == "mmrtg-nuclear" and destination == "mars":
        tradeoffs.append(
            "Radioisotope power provides strong margin at Mars but uses a large share of your fictional budget compared to solar arrays."
        )
    if len(insts) >= 2 and total_cost <= budget_limit:
        tradeoffs.append("Balanced multi-instrument payload increases scientific return while remaining within budget.")
    if budget_limit - total_cost >= 10:
        tradeoffs.append(f"Kept {budget_limit - total_cost} MC reserve margin for unexpected engineering costs.")

    if issues:
        score = clamp_score(max(10, 45 - len(issues) * 10), 100)
        passed = False
    else:
        reserve_bonus = min(15, (budget_limit - total_cost))
        margin_bonus = min(10, power_margin)
        score = clamp_score(min(75, 30 + int(science_value * 0.6)) + reserve_bonus + margin_bonus, 100)
        passed = True

    return (
        score,
        100,
        passed,
        {
            "scenario_id": scenario_payload.get("scenario_id"),
            "destination": destination,
            "budget_limit": budget_limit,
            "budget_used": total_cost,
            "budget_remaining": budget_limit - total_cost,
            "power_supplied": pw["power_output"],
            "power_required": total_power_draw,
            "power_margin": power_margin,
            "science_value": science_value,
            "compatibility_issues": issues,
            "tradeoff_explanations": tradeoffs,
            "educational_note": "Uses fictional Mission Credits (MC) and simplified compatibility rules.",
        },
    )
