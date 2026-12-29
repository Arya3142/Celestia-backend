"""Pydantic schemas for NASA mission catalogue endpoints."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class MissionDestinationSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    destination_id: str
    destination_name: str
    destination_kind: str
    is_primary: bool


class MissionSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    agency: str
    status: str
    mission_type: str
    launch_date: date | None
    end_date: date | None
    spacecraft: str | None
    description: str
    objectives: list[str]
    achievements: list[str]
    image_url: str | None
    destinations: list[MissionDestinationSchema]
    source_name: str
    source_url: str
    verification_status: str
    last_verified_at: datetime
