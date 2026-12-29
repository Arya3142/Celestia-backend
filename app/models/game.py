"""Game and GameQuestion ORM models."""

from __future__ import annotations

from sqlalchemy import (
    JSON,
    Boolean,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin


class Game(Base, TimestampMixin):
    __tablename__ = "games"

    id: Mapped[str] = mapped_column(String(60), primary_key=True)
    title: Mapped[str] = mapped_column(String(140), unique=True, nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    difficulty_levels: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    abstraction_note: Mapped[str] = mapped_column(Text, nullable=False)
    max_score: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    questions: Mapped[list[GameQuestion]] = relationship(
        "GameQuestion",
        back_populates="game",
        cascade="all, delete-orphan",
        lazy="select",
    )


class GameQuestion(Base, TimestampMixin):
    __tablename__ = "game_questions"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    game_id: Mapped[str] = mapped_column(
        String(60),
        ForeignKey("games.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    difficulty: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    answer_key: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    points: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    source_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    sequence_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    game: Mapped[Game] = relationship("Game", back_populates="questions")

    __table_args__ = (
        UniqueConstraint("game_id", "sequence_order", "difficulty", name="uq_game_question_seq"),
        Index("ix_game_questions_lookup", "game_id", "difficulty"),
    )
