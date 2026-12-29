"""Rule-based educational mission simulation engine (non-trajectory abstraction)."""

from __future__ import annotations

import uuid
from typing import Any

from app.core.exceptions import ForbiddenError, NotFoundError, ValidationDomainError
from app.models import Simulation, SimulationEvent
from app.repositories.activity_repository import ActivityRepository
from app.schemas.simulation import SimulationCreateRequest
from app.services.scoring_service import clamp_score

EDUCATIONAL_DISCLAIMER = (
    "Educational rule-based simulation using fictional cost credits and simplified subsystem checks. "
    "It does not compute real spacecraft trajectories, launch windows, or orbital mechanics."
)

_DESTINATION_PROFILES: dict[str, dict[str, Any]] = {
    "moon": {"distance_au": 1.0, "radiation": "moderate", "outer": False, "base_difficulty": 10},
    "mercury": {"distance_au": 0.39, "radiation": "high", "outer": False, "base_difficulty": 25},
    "venus": {"distance_au": 0.72, "radiation": "moderate", "outer": False, "base_difficulty": 22},
    "mars": {"distance_au": 1.52, "radiation": "moderate", "outer": False, "base_difficulty": 18},
    "ceres": {"distance_au": 2.77, "radiation": "moderate", "outer": False, "base_difficulty": 24},
    "jupiter": {"distance_au": 5.2, "radiation": "extreme", "outer": True, "base_difficulty": 35},
    "saturn": {"distance_au": 9.58, "radiation": "high", "outer": True, "base_difficulty": 38},
    "uranus": {"distance_au": 19.2, "radiation": "high", "outer": True, "base_difficulty": 44},
    "neptune": {"distance_au": 30.05, "radiation": "high", "outer": True, "base_difficulty": 48},
    "pluto": {"distance_au": 39.48, "radiation": "moderate", "outer": True, "base_difficulty": 50},
}

_SPACECRAFT_CATALOG: dict[str, dict[str, Any]] = {
    "small-orbiter": {"cost": 25, "max_instruments": 2, "shielding": 1, "surface": False, "energy_cap": 45},
    "flagship-orbiter": {"cost": 45, "max_instruments": 4, "shielding": 3, "surface": False, "energy_cap": 85},
    "surface-rover": {"cost": 40, "max_instruments": 3, "shielding": 2, "surface": True, "energy_cap": 70},
    "deep-space-probe": {"cost": 50, "max_instruments": 4, "shielding": 3, "surface": False, "energy_cap": 90},
}

_POWER_CATALOG: dict[str, dict[str, Any]] = {
    "solar-standard": {"cost": 15, "output": 35, "outer_capable": False},
    "solar-high-eff": {"cost": 25, "output": 55, "outer_capable": False},
    "mmrtg-nuclear": {"cost": 45, "output": 52, "outer_capable": True},
}

_COMMS_CATALOG: dict[str, dict[str, Any]] = {
    "xband-medium": {"cost": 15, "power_draw": 10, "max_range_au": 2.8, "data_rate": "medium"},
    "kaband-high": {"cost": 28, "power_draw": 16, "max_range_au": 45.0, "data_rate": "high"},
    "deep-space-optical": {"cost": 36, "power_draw": 20, "max_range_au": 20.0, "data_rate": "very_high"},
}

_INSTRUMENT_CATALOG: dict[str, dict[str, Any]] = {
    "camera": {"cost": 12, "power_draw": 8, "science": 18, "label": "Multispectral Camera"},
    "spectrometer": {"cost": 18, "power_draw": 10, "science": 24, "label": "Infrared Spectrometer"},
    "magnetometer": {"cost": 10, "power_draw": 6, "science": 15, "label": "Fluxgate Magnetometer"},
    "radar": {"cost": 22, "power_draw": 14, "science": 28, "label": "Subsurface Radar Sounder"},
    "drill": {"cost": 20, "power_draw": 15, "science": 26, "label": "Core Sample Drill"},
    "seismometer": {"cost": 14, "power_draw": 6, "science": 19, "label": "Planetary Seismometer"},
}

_SURFACE_TARGETS = frozenset({"moon", "mars", "ceres"})


class SimulationService:
    def __init__(self, repo: ActivityRepository) -> None:
        self.repo = repo

    def run_simulation(
        self,
        *,
        request: SimulationCreateRequest,
        owner_session_hash: str,
    ) -> Simulation:
        dest = _DESTINATION_PROFILES[request.destination]
        sc = _SPACECRAFT_CATALOG[request.spacecraft]
        pw = _POWER_CATALOG[request.power_system]
        cm = _COMMS_CATALOG[request.comms_system]

        if len({i.strip().lower() for i in request.instruments}) != len(request.instruments):
            raise ValidationDomainError("Duplicate instruments cannot be mounted on the same mission.")

        chosen_instruments: list[dict[str, Any]] = []
        for inst_id in request.instruments:
            key = inst_id.strip().lower()
            if key not in _INSTRUMENT_CATALOG:
                raise ValidationDomainError(
                    f"Unknown instrument '{inst_id}'. Allowed: {sorted(_INSTRUMENT_CATALOG.keys())}."
                )
            chosen_instruments.append({"id": key, **_INSTRUMENT_CATALOG[key]})

        budget_used = sc["cost"] + pw["cost"] + cm["cost"] + sum(i["cost"] for i in chosen_instruments)
        power_draw = cm["power_draw"] + sum(i["power_draw"] for i in chosen_instruments)
        power_output = pw["output"]
        if dest["outer"] and not pw["outer_capable"]:
            # Heavily attenuated sunlight in the outer solar system (simplified educational factor)
            power_output = max(8, int(pw["output"] * 0.2))

        energy_margin = power_output - power_draw
        science_points = sum(i["science"] for i in chosen_instruments)

        score = 60
        recommendations: list[str] = []
        events: list[SimulationEvent] = []
        seq = 1

        def add_event(phase: str, title: str, severity: str, note: str, e_delta: int, s_delta: int) -> None:
            nonlocal seq, score
            events.append(
                SimulationEvent(
                    sequence_order=seq,
                    phase=phase,
                    event_title=title,
                    severity=severity,
                    outcome_note=note,
                    energy_delta=e_delta,
                    score_delta=s_delta,
                )
            )
            score += s_delta
            seq += 1

        # 1. Budget & configuration check
        if budget_used > request.fictional_budget:
            over = budget_used - request.fictional_budget
            add_event(
                "Pre-Launch Review",
                "Fictional Budget Overrun",
                "critical",
                f"Design exceeded the fictional budget by {over} credits ({budget_used}/{request.fictional_budget}).",
                0,
                -30,
            )
            recommendations.append("Reduce instrument count or choose a lower-cost spacecraft bus to preserve reserve margin.")
        else:
            reserve = request.fictional_budget - budget_used
            add_event(
                "Pre-Launch Review",
                "Configuration Approved",
                "info",
                f"All systems fit within budget with {reserve} fictional credits in reserve.",
                0,
                10,
            )

        # 2. Instrument capacity check
        if len(chosen_instruments) > sc["max_instruments"]:
            add_event(
                "Integration",
                "Payload Bay Overload",
                "critical",
                f"{request.spacecraft} supports up to {sc['max_instruments']} instruments; {len(chosen_instruments)} selected.",
                -10,
                -25,
            )
            recommendations.append("Upgrade the spacecraft class or select fewer instruments to meet payload limits.")

        # 3. Surface compatibility check
        if sc["surface"] and request.destination not in _SURFACE_TARGETS:
            add_event(
                "Entry & Landing",
                "Incompatible Landing Target",
                "critical",
                f"A surface rover cannot operate on {request.destination} in this educational model.",
                0,
                -40,
            )
            recommendations.append("Select an orbiter or deep-space probe for gas giants, ice giants, or Venus.")

        # 4. Cruise power & outer planet sunlight check
        if dest["outer"] and not pw["outer_capable"]:
            add_event(
                "Cruise Phase",
                "Severe Solar Attenuation",
                "critical",
                f"At {dest['distance_au']} AU, sunlight is far weaker; solar arrays produced only {power_output} power units.",
                -25,
                -30,
            )
            recommendations.append("Use a radioisotope power system (mmrtg-nuclear) for missions beyond the asteroid belt.")
        elif energy_margin < 0:
            add_event(
                "Science Operations",
                "Power Budget Deficit",
                "warning",
                f"Instruments and comms require {power_draw} units, exceeding available {power_output} units.",
                energy_margin,
                -18,
            )
            recommendations.append("Increase power generation or swap high-draw instruments to keep positive energy margin.")
        else:
            add_event(
                "Science Operations",
                "Nominal Power Margin",
                "info",
                f"Power system supplies {power_output} units with +{energy_margin} reserve during science observations.",
                energy_margin,
                12,
            )

        # 5. Communications range check
        if dest["distance_au"] > cm["max_range_au"]:
            add_event(
                "Telemetry Downlink",
                "Signal Range Exceeded",
                "critical",
                f"{request.comms_system} max range ({cm['max_range_au']} AU) cannot reach {request.destination} ({dest['distance_au']} AU).",
                0,
                -25,
            )
            recommendations.append("Choose Ka-Band high-gain communications for distant outer solar system targets.")
        else:
            add_event(
                "Telemetry Downlink",
                "Deep Space Link Established",
                "info",
                f"Successfully routed {cm['data_rate'].replace('_', ' ')} rate telemetry from {dest['distance_au']} AU.",
                -4,
                10,
            )

        # 6. Radiation environment check
        if dest["radiation"] == "extreme" and sc["shielding"] < 3:
            add_event(
                "Target Environment",
                "Radiation Belt Fault",
                "warning",
                f"{request.destination.title()} has extreme radiation; limited shielding caused temporary safe mode.",
                -8,
                -15,
            )
            recommendations.append("Use a flagship orbiter or deep-space probe with stronger shielding for Jupiter missions.")

        # 7. Science return milestone
        science_bonus = min(15, int(science_points / 5))
        add_event(
            "Primary Science",
            "Objectives Evaluated",
            "info",
            f"Payload delivered {science_points} educational science points toward {len(request.scientific_objectives)} objective(s).",
            -5,
            science_bonus,
        )

        final_score = clamp_score(score, 100)
        has_critical = any(e.severity == "critical" for e in events)
        if final_score >= 75 and not has_critical:
            outcome = "Success"
            summary = (
                f"Simulated mission '{request.mission_name}' to {request.destination.title()} succeeded "
                f"with balanced power, compatible subsystems, and a score of {final_score}/100."
            )
        elif final_score >= 45:
            outcome = "Partial Success"
            summary = (
                f"Simulated mission '{request.mission_name}' achieved partial objectives at "
                f"{request.destination.title()} ({final_score}/100), but faced engineering trade-off penalties."
            )
        else:
            outcome = "Mission Failure"
            summary = (
                f"Simulated mission '{request.mission_name}' failed critical subsystem checks for "
                f"{request.destination.title()} ({final_score}/100). Review the recommendations to redesign."
            )

        if not recommendations:
            recommendations.append(
                "Explore a more distant destination such as Jupiter or Saturn to test outer-planet power and communications trade-offs."
            )

        simulation = Simulation(
            id=str(uuid.uuid4()),
            owner_session_hash=owner_session_hash,
            mission_name=request.mission_name.strip(),
            destination_id=request.destination,
            spacecraft_id=request.spacecraft,
            power_system_id=request.power_system,
            comms_system_id=request.comms_system,
            configuration_json=request.model_dump(),
            resource_summary_json={
                "budget_total": request.fictional_budget,
                "budget_used": budget_used,
                "budget_remaining": request.fictional_budget - budget_used,
                "power_output": power_output,
                "power_draw": power_draw,
                "power_margin": energy_margin,
                "science_value": science_points,
                "distance_au": dest["distance_au"],
                "educational_disclaimer": EDUCATIONAL_DISCLAIMER,
            },
            recommendations_json=recommendations,
            budget_total=request.fictional_budget,
            budget_used=budget_used,
            outcome=outcome,
            score=final_score,
            summary_explanation=summary,
            events=events,
        )
        return self.repo.save_simulation(simulation)

    def get_simulation(self, simulation_id: str, owner_session_hash: str) -> Simulation:
        sim = self.repo.get_simulation(simulation_id)
        if sim is None:
            raise NotFoundError(f"Simulation '{simulation_id}' was not found.")
        if sim.owner_session_hash != owner_session_hash:
            raise ForbiddenError("You do not have permission to view this simulation.")
        return sim
