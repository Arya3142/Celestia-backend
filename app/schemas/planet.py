"""Pydantic schemas for Planet and DwarfPlanet endpoints."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class RelatedMissionSummary(BaseModel):
    id: str
    name: str
    status: str
    mission_type: str
    source_url: str


class PlanetSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    classification: str
    order_from_sun: int
    diameter_km: float | None
    distance_from_sun_au: float | None
    gravity_m_s2: float | None
    orbital_period_days: float | None
    known_moons: int | None
    has_rings: bool
    image_url: str | None
    source_name: str
    source_url: str
    verification_status: str
    last_verified_at: datetime


class PlanetDetail(PlanetSummary):
    mass_10e24_kg: float | None
    density_kg_m3: float | None
    escape_velocity_km_s: float | None
    distance_from_sun_10e6_km: float | None
    rotation_period_hours: float | None
    axial_tilt_deg: float | None
    mean_temperature_c: float | None
    atmosphere_summary: str | None
    description: str
    key_facts: list[str]
    related_missions: list[RelatedMissionSummary] = []


class DwarfPlanetSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    region: str
    discovery_year: int | None
    mean_radius_km: float | None
    mass_kg_scientific: str | None
    semi_major_axis_au: float | None
    orbital_period_years: float | None
    rotation_period_hours: float | None
    known_moons: int | None
    has_rings: bool
    description: str
    key_facts: list[str]
    image_url: str | None
    source_name: str
    source_url: str
    verification_status: str
    last_verified_at: datetime
