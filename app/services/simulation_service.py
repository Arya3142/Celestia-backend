"""Rule-based educational mission simulation engine (all 8 planets, 5 dwarf planets, and Moon)."""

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

# Verified mean solar distances (AU) from NASA NSSDCA Planetary Fact Sheet & NASA Science Dwarf Planets
DESTINATION_PROFILES: dict[str, dict[str, Any]] = {
    "moon": {"label": "Moon", "kind": "moon", "distance_au": 1.0, "radiation": "moderate", "outer": False, "surface_rover_ok": True, "source_url": "https://science.nasa.gov/moon/"},
    "mercury": {"label": "Mercury", "kind": "planet", "distance_au": 0.387, "radiation": "high", "outer": False, "surface_rover_ok": False, "source_url": "https://nssdc.gsfc.nasa.gov/planetary/factsheet/"},
    "venus": {"label": "Venus", "kind": "planet", "distance_au": 0.723, "radiation": "moderate", "outer": False, "surface_rover_ok": False, "source_url": "https://nssdc.gsfc.nasa.gov/planetary/factsheet/"},
    "earth": {"label": "Earth", "kind": "planet", "distance_au": 1.0, "radiation": "low", "outer": False, "surface_rover_ok": True, "source_url": "https://nssdc.gsfc.nasa.gov/planetary/factsheet/"},
    "mars": {"label": "Mars", "kind": "planet", "distance_au": 1.524, "radiation": "moderate", "outer": False, "surface_rover_ok": True, "source_url": "https://nssdc.gsfc.nasa.gov/planetary/factsheet/"},
    "jupiter": {"label": "Jupiter", "kind": "planet", "distance_au": 5.204, "radiation": "extreme", "outer": True, "surface_rover_ok": False, "source_url": "https://nssdc.gsfc.nasa.gov/planetary/factsheet/"},
    "saturn": {"label": "Saturn", "kind": "planet", "distance_au": 9.582, "radiation": "high", "outer": True, "surface_rover_ok": False, "source_url": "https://nssdc.gsfc.nasa.gov/planetary/factsheet/"},
    "uranus": {"label": "Uranus", "kind": "planet", "distance_au": 19.2, "radiation": "high", "outer": True, "surface_rover_ok": False, "source_url": "https://nssdc.gsfc.nasa.gov/planetary/factsheet/"},
    "neptune": {"label": "Neptune", "kind": "planet", "distance_au": 30.05, "radiation": "high", "outer": True, "surface_rover_ok": False, "source_url": "https://nssdc.gsfc.nasa.gov/planetary/factsheet/"},
    "ceres": {"label": "Ceres", "kind": "dwarf_planet", "distance_au": 2.77, "radiation": "moderate", "outer": False, "surface_rover_ok": True, "source_url": "https://science.nasa.gov/dwarf-planets/ceres/"},
    "pluto": {"label": "Pluto", "kind": "dwarf_planet", "distance_au": 39.48, "radiation": "moderate", "outer": True, "surface_rover_ok": False, "source_url": "https://science.nasa.gov/dwarf-planets/pluto/"},
    "haumea": {"label": "Haumea", "kind": "dwarf_planet", "distance_au": 43.1, "radiation": "moderate", "outer": True, "surface_rover_ok": False, "source_url": "https://science.nasa.gov/dwarf-planets/haumea/"},
    "makemake": {"label": "Makemake", "kind": "dwarf_planet", "distance_au": 45.4, "radiation": "moderate", "outer": True, "surface_rover_ok": False, "source_url": "https://science.nasa.gov/dwarf-planets/makemake/"},
    "eris": {"label": "Eris", "kind": "dwarf_planet", "distance_au": 67.7, "radiation": "moderate", "outer": True, "surface_rover_ok": False, "source_url": "https://science.nasa.gov/dwarf-planets/eris/"},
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

# Note: Kuiper Belt / Scattered Disk targets (Pluto, Haumea, Makemake, Eris) are
# supported with extended Ka-band range in this simplified educational model.
_COMMS_CATALOG: dict[str, dict[str, Any]] = {
    "xband-medium": {"cost": 15, "power_draw": 10, "max_range_au": 2.8, "data_rate": "medium"},
    "kaband-high": {"cost": 28, "power_draw": 16, "max_range_au": 75.0, "data_rate": "high"},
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


def list_supported_destinations() -> list[dict[str, Any]]:
    """Return canonical destination metadata for frontend-backend schema alignment."""
    return [
        {
            "id": dest_id,
            "label": profile["label"],
            "kind": profile["kind"],
            "distance_au": profile["distance_au"],
            "outer_solar_system": profile["outer"],
            "surface_rover_compatible": profile["surface_rover_ok"],
            "units": {"distance_au": "AU"},
            "data_type": "verified_catalogue",
            "source_url": profile["source_url"],
        }
        for dest_id, profile in DESTINATION_PROFILES.items()
    ]


class SimulationService:
    def __init__(self, repo: ActivityRepository) -> None:
        self.repo = repo

    def run_simulation(
        self,
        *,
        request: SimulationCreateRequest,
        owner_session_hash: str,
    ) -> Simulation:
        dest = DESTINATION_PROFILES.get(request.destination)
        if dest is None:
            raise ValidationDomainError(
                f"Unsupported destination '{request.destination}'. "
                f"Allowed destinations: {', '.join(DESTINATION_PROFILES.keys())}."
            )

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
            power_output = max(6, int(pw["output"] * 0.2))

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
        if sc["surface"] and not dest["surface_rover_ok"]:
            add_event(
                "Entry & Landing",
                "Incompatible Landing Target",
                "critical",
                f"A surface rover cannot operate on {dest['label']} in this educational model.",
                0,
                -40,
            )
            recommendations.append(
                f"Select an orbiter or deep-space probe for {dest['label']} due to its environment or distance."
            )

        # 4. Thermal / inner solar system note for Mercury/Venus
        if request.destination in {"mercury", "venus"} and sc["shielding"] < 2:
            add_event(
                "Target Environment",
                "Thermal Shielding Stress",
                "warning",
                f"High solar heating near {dest['label']} ({dest['distance_au']} AU) strained the compact spacecraft bus.",
                -6,
                -12,
            )
            recommendations.append("Choose a flagship orbiter or deep-space probe with stronger shielding for inner-planet heat.")

        # 5. Cruise power & outer planet sunlight check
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

        # 6. Communications range check
        if dest["distance_au"] > cm["max_range_au"]:
            add_event(
                "Telemetry Downlink",
                "Signal Range Exceeded",
                "critical",
                f"{request.comms_system} max range ({cm['max_range_au']} AU) cannot reach {dest['label']} ({dest['distance_au']} AU).",
                0,
                -25,
            )
            recommendations.append("Choose Ka-Band high-gain communications for distant outer solar system and Kuiper Belt targets.")
        else:
            add_event(
                "Telemetry Downlink",
                "Deep Space Link Established",
                "info",
                f"Successfully routed {cm['data_rate'].replace('_', ' ')} rate telemetry from {dest['distance_au']} AU.",
                -4,
                10,
            )

        # 7. Radiation environment check
        if dest["radiation"] == "extreme" and sc["shielding"] < 3:
            add_event(
                "Target Environment",
                "Radiation Belt Fault",
                "warning",
                f"{dest['label']} has extreme radiation; limited shielding caused temporary safe mode.",
                -8,
                -15,
            )
            recommendations.append("Use a flagship orbiter or deep-space probe with stronger shielding for Jupiter missions.")

        # 8. Science return milestone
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
                f"Simulated mission '{request.mission_name}' to {dest['label']} succeeded "
                f"with balanced power, compatible subsystems, and a score of {final_score}/100."
            )
        elif final_score >= 45:
            outcome = "Partial Success"
            summary = (
                f"Simulated mission '{request.mission_name}' achieved partial objectives at "
                f"{dest['label']} ({final_score}/100), but faced engineering trade-off penalties."
            )
        else:
            outcome = "Mission Failure"
            summary = (
                f"Simulated mission '{request.mission_name}' failed critical subsystem checks for "
                f"{dest['label']} ({final_score}/100). Review the recommendations to redesign."
            )

        if not recommendations:
            recommendations.append(
                "Explore a distant dwarf planet such as Pluto or Eris to test outer-system power and communications trade-offs."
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
                "units": {"budget": "fictional Mission Credits", "distance_au": "AU", "power": "model units"},
                "data_type": "fictional_educational_model",
                "distance_source_url": dest["source_url"],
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
