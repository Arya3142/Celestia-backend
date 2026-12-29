"""Pydantic schemas for educational games, questions, and server-validated attempts."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class GameSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    category: str
    difficulty_levels: list[str]
    description: str
    abstraction_note: str
    max_score: int
    is_active: bool


class GameQuestionPublic(BaseModel):
    """Public question representation — strictly omits answer_key."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    game_id: str
    difficulty: str
    prompt: str
    payload: dict[str, Any]
    points: int
    source_name: str | None
    source_url: str | None
    sequence_order: int


class GameAttemptRequest(BaseModel):
    """Client submission — intentionally forbids any client-supplied score field."""

    model_config = ConfigDict(extra="forbid")

    difficulty: Literal["easy", "medium", "hard"] = "easy"
    question_id: str | None = Field(default=None, max_length=80)
    answers: dict[str, str] | None = None
    moves: list[Literal["N", "S", "E", "W"]] | None = Field(default=None, max_length=120)
    budget_design: dict[str, Any] | None = None
    selected_packets: list[str] | None = Field(default=None, max_length=20)
    matches: dict[str, str] | None = None


class GameAttemptResponse(BaseModel):
    attempt_id: str
    game_id: str
    difficulty: str
    server_score: int
    max_possible_score: int
    passed: bool
    attempt_status: Literal["passed", "needs_retry"]
    explanation: str
    data_type: str = "educational_abstraction"
    evaluation: dict[str, Any]
    created_at: datetime
