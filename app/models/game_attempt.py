"""GameAttempt ORM model storing server-validated game submissions."""

from __future__ import annotations

from sqlalchemy import JSON, Boolean, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin


class GameAttempt(Base, TimestampMixin):
    __tablename__ = "game_attempts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    game_id: Mapped[str] = mapped_column(
        String(60),
        ForeignKey("games.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    owner_session_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    difficulty: Mapped[str] = mapped_column(String(30), nullable=False)

    submitted_payload: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    evaluation_detail: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    server_score: Mapped[int] = mapped_column(Integer, nullable=False)
    max_possible_score: Mapped[int] = mapped_column(Integer, nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    __table_args__ = (
        Index("ix_game_attempts_owner_game", "owner_session_hash", "game_id"),
    )
