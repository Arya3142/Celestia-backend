"""Planet ORM model."""

from __future__ import annotations

from sqlalchemy import JSON, Boolean, Float, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, SourceProvenanceMixin, TimestampMixin


class Planet(Base, TimestampMixin, SourceProvenanceMixin):
    __tablename__ = "planets"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    classification: Mapped[str] = mapped_column(String(60), nullable=False)
    order_from_sun: Mapped[int] = mapped_column(Integer, unique=True, nullable=False, index=True)

    # Verified metric physical & orbital measurements (NASA NSSDCA Planetary Fact Sheet)
    mass_10e24_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    diameter_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    density_kg_m3: Mapped[float | None] = mapped_column(Float, nullable=True)
    gravity_m_s2: Mapped[float | None] = mapped_column(Float, nullable=True)
    escape_velocity_km_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    distance_from_sun_10e6_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    distance_from_sun_au: Mapped[float | None] = mapped_column(Float, nullable=True)
    orbital_period_days: Mapped[float | None] = mapped_column(Float, nullable=True)
    rotation_period_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
    axial_tilt_deg: Mapped[float | None] = mapped_column(Float, nullable=True)
    mean_temperature_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    known_moons: Mapped[int | None] = mapped_column(Integer, nullable=True)
    has_rings: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    atmosphere_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    key_facts: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    image_url: Mapped[str | None] = mapped_column(String(512), nullable=True)

    __table_args__ = (Index("ix_planets_classification", "classification"),)
