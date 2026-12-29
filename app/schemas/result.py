"""Pydantic schemas for owner-scoped persistent educational results."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ResultCreateRequest(BaseModel):
    """Persist a server-verified game attempt or simulation as a result.

    Intentionally rejects arbitrary score fields — scores are always copied
    from the server-computed game_attempt or simulation owned by the caller.
    """

    model_config = ConfigDict(extra="forbid")

    result_type: Literal["game", "simulation"]
    source_record_id: str = Field(min_length=8, max_length=64)


class ResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    result_type: str
    reference_id: str
    title: str
    server_score: int
    max_score: int
    performance_tier: str
    summary: str
    details_json: dict[str, Any]
    created_at: datetime
