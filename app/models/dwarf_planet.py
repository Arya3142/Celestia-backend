"""DwarfPlanet ORM model."""

from __future__ import annotations

from sqlalchemy import JSON, Boolean, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, SourceProvenanceMixin, TimestampMixin


class DwarfPlanet(Base, TimestampMixin, SourceProvenanceMixin):
    __tablename__ = "dwarf_planets"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    region: Mapped[str] = mapped_column(String(120), nullable=False)
    discovery_year: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Verified metric measurements (nullable if NASA/JPL leaves a field uncertain)
    mean_radius_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    mass_kg_scientific: Mapped[str | None] = mapped_column(String(40), nullable=True)
    semi_major_axis_au: Mapped[float | None] = mapped_column(Float, nullable=True)
    orbital_period_years: Mapped[float | None] = mapped_column(Float, nullable=True)
    rotation_period_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
    known_moons: Mapped[int | None] = mapped_column(Integer, nullable=True)
    has_rings: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    description: Mapped[str] = mapped_column(Text, nullable=False)
    key_facts: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    image_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
