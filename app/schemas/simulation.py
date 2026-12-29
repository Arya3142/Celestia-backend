"""Pydantic schemas for the rule-based educational mission simulation."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

SupportedDestination = Literal[
    "mercury",
    "venus",
    "earth",
    "mars",
    "jupiter",
    "saturn",
    "uranus",
    "neptune",
    "ceres",
    "pluto",
    "haumea",
    "makemake",
    "eris",
    "moon",
]

SUPPORTED_DESTINATIONS: tuple[str, ...] = (
    "mercury",
    "venus",
    "earth",
    "mars",
    "jupiter",
    "saturn",
    "uranus",
    "neptune",
    "ceres",
    "pluto",
    "haumea",
    "makemake",
    "eris",
    "moon",
)


class SimulationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mission_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
    destination: SupportedDestination
    scientific_objectives: list[str] = Field(min_length=1, max_length=5)
    spacecraft: Literal["small-orbiter", "flagship-orbiter", "surface-rover", "deep-space-probe"]
    instruments: list[str] = Field(min_length=1, max_length=5)
    power_system: Literal["solar-standard", "solar-high-eff", "mmrtg-nuclear"]
    comms_system: Literal["xband-medium", "kaband-high", "deep-space-optical"]
    fictional_budget: int = Field(ge=60, le=200)
    selected_resources: dict[str, Any] = Field(default_factory=dict)


class SimulationEventSchema(BaseModel):
    sequence_order: int
    phase: str
    event_title: str
    severity: str
    outcome_note: str
    energy_delta: int
    score_delta: int


class SimulationResponse(BaseModel):
    simulation_id: str
    mission_name: str
    destination: str
    spacecraft: str
    power_system: str
    comms_system: str
    budget_total: int
    budget_used: int
    budget_remaining: int
    outcome: str
    score: int
    summary_explanation: str
    resource_summary: dict[str, Any]
    events: list[SimulationEventSchema]
    recommendations: list[str]
    data_type: str = "fictional_educational_model"
    educational_disclaimer: str
    created_at: datetime
