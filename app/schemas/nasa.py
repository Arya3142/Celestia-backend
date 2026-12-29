"""Pydantic schemas for verified live NASA data endpoints."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class ApodItem(BaseModel):
    date: str
    title: str
    explanation: str
    media_type: str
    url: str | None
    hdurl: str | None = None
    copyright: str | None = None
    credit: str | None = None
    source_name: str
    source_url: str
    retrieved_at: str
    verification_status: str = "live"


class NasaImageItem(BaseModel):
    nasa_id: str
    title: str
    description: str | None = None
    date_created: str | None = None
    center: str | None = None
    media_type: str
    thumbnail_url: str | None = None
    asset_manifest_url: str | None = None
    source_url: str


class AsteroidRecord(BaseModel):
    id: str
    name: str
    absolute_magnitude_h: float | None = None
    estimated_diameter_min_km: float | None = None
    estimated_diameter_max_km: float | None = None
    is_potentially_hazardous_asteroid: bool | None = None
    close_approach_date: str | None = None
    relative_velocity_km_s: float | None = None
    miss_distance_km: float | None = None
    orbiting_body: str | None = None
    nasa_jpl_url: str | None = None
    educational_classification_note: str


class EpicImageItem(BaseModel):
    identifier: str
    caption: str
    date: str
    image_name: str
    image_url: str
    centroid_coordinates: dict[str, Any] | None = None
    source_url: str


class EonetEventItem(BaseModel):
    id: str
    title: str
    description: str | None = None
    categories: list[str]
    closed: str | None = None
    latest_date: str | None = None
    coordinates: Any = None
    source_urls: list[str]
    link: str


class SpaceWeatherItem(BaseModel):
    event_type: str
    event_id: str
    start_time: str | None = None
    peak_time: str | None = None
    class_type: str | None = None
    note: str | None = None
    link: str | None = None
