"""Simulation and SimulationEvent ORM models."""

from __future__ import annotations

from sqlalchemy import JSON, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin


class Simulation(Base, TimestampMixin):
    __tablename__ = "simulations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    owner_session_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    mission_name: Mapped[str] = mapped_column(String(120), nullable=False)
    destination_id: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    spacecraft_id: Mapped[str] = mapped_column(String(60), nullable=False)
    power_system_id: Mapped[str] = mapped_column(String(60), nullable=False)
    comms_system_id: Mapped[str] = mapped_column(String(60), nullable=False)

    configuration_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    resource_summary_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    recommendations_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)

    budget_total: Mapped[int] = mapped_column(Integer, nullable=False)
    budget_used: Mapped[int] = mapped_column(Integer, nullable=False)
    outcome: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    summary_explanation: Mapped[str] = mapped_column(Text, nullable=False)

    events: Mapped[list[SimulationEvent]] = relationship(
        "SimulationEvent",
        back_populates="simulation",
        cascade="all, delete-orphan",
        order_by="SimulationEvent.sequence_order",
        lazy="selectin",
    )

    __table_args__ = (
        Index("ix_simulations_owner_created", "owner_session_hash", "created_at"),
    )


class SimulationEvent(Base, TimestampMixin):
    __tablename__ = "simulation_events"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    simulation_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("simulations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sequence_order: Mapped[int] = mapped_column(Integer, nullable=False)
    phase: Mapped[str] = mapped_column(String(60), nullable=False)
    event_title: Mapped[str] = mapped_column(String(160), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    outcome_note: Mapped[str] = mapped_column(Text, nullable=False)
    energy_delta: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    score_delta: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    simulation: Mapped[Simulation] = relationship("Simulation", back_populates="events")
