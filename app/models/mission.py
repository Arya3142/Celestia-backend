"""Mission and MissionDestination ORM models."""

from __future__ import annotations

from sqlalchemy import (
    JSON,
    Date,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, SourceProvenanceMixin, TimestampMixin


class Mission(Base, TimestampMixin, SourceProvenanceMixin):
    __tablename__ = "missions"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), unique=True, nullable=False, index=True)
    agency: Mapped[str] = mapped_column(String(120), default="NASA", nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    mission_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    launch_date: Mapped[Date | None] = mapped_column(Date, nullable=True, index=True)
    end_date: Mapped[Date | None] = mapped_column(Date, nullable=True)
    spacecraft: Mapped[str | None] = mapped_column(String(180), nullable=True)

    description: Mapped[str] = mapped_column(Text, nullable=False)
    objectives: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    achievements: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    image_url: Mapped[str | None] = mapped_column(String(512), nullable=True)

    destinations: Mapped[list[MissionDestination]] = relationship(
        "MissionDestination",
        back_populates="mission",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    __table_args__ = (
        Index("ix_missions_status_type", "status", "mission_type"),
    )


class MissionDestination(Base, TimestampMixin):
    __tablename__ = "mission_destinations"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    mission_id: Mapped[str] = mapped_column(
        String(80),
        ForeignKey("missions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    destination_id: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    destination_name: Mapped[str] = mapped_column(String(120), nullable=False)
    destination_kind: Mapped[str] = mapped_column(String(40), nullable=False)
    is_primary: Mapped[bool] = mapped_column(default=True, nullable=False)

    mission: Mapped[Mission] = relationship("Mission", back_populates="destinations")

    __table_args__ = (
        UniqueConstraint("mission_id", "destination_id", name="uq_mission_destination"),
        Index("ix_mission_dest_name", "destination_name"),
    )
