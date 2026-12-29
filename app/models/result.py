"""Result ORM model for persistent, owner-scoped educational outcomes."""

from __future__ import annotations

from sqlalchemy import JSON, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin


class Result(Base, TimestampMixin):
    __tablename__ = "results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    owner_session_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    result_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)  # game | simulation
    game_attempt_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("game_attempts.id", ondelete="SET NULL"),
        nullable=True,
        unique=True,
    )
    simulation_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("simulations.id", ondelete="SET NULL"),
        nullable=True,
        unique=True,
    )
    reference_id: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)

    # Always derived server-side from the referenced game_attempt or simulation
    server_score: Mapped[int] = mapped_column(Integer, nullable=False)
    max_score: Mapped[int] = mapped_column(Integer, nullable=False)
    performance_tier: Mapped[str] = mapped_column(String(40), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    details_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    __table_args__ = (
        Index("ix_results_owner_type", "owner_session_hash", "result_type"),
    )
