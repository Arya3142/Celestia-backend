"""Shared Pydantic v2 response envelope and pagination helpers."""

from __future__ import annotations

from datetime import datetime, timezone
from math import ceil
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


def utc_iso_now() -> str:
    """Return current UTC timestamp formatted as ISO 8601."""
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class ResponseMeta(BaseModel):
    source: str
    last_updated: str = Field(default_factory=utc_iso_now)
    source_url: str | None = None
    verification_status: str | None = None
    data_type: str | None = None
    cached: bool | None = None
    catalogue_note: str | None = None
    page: int | None = None
    limit: int | None = None
    total: int | None = None
    total_pages: int | None = None


class ApiSuccess(BaseModel, Generic[T]):
    success: bool = True
    data: T
    meta: ResponseMeta


class ApiErrorDetail(BaseModel):
    code: str
    message: str


class ApiError(BaseModel):
    success: bool = False
    error: ApiErrorDetail


def build_pagination_meta(
    *,
    source: str,
    page: int,
    limit: int,
    total: int,
    source_url: str | None = None,
    data_type: str | None = None,
    catalogue_note: str | None = None,
    last_updated: str | None = None,
) -> ResponseMeta:
    return ResponseMeta(
        source=source,
        source_url=source_url,
        data_type=data_type,
        catalogue_note=catalogue_note,
        last_updated=last_updated or utc_iso_now(),
        page=page,
        limit=limit,
        total=total,
        total_pages=max(1, ceil(total / limit)) if total > 0 else 0,
    )


def success_response(
    data: Any,
    *,
    source: str,
    last_updated: str | None = None,
    source_url: str | None = None,
    verification_status: str | None = None,
    data_type: str | None = None,
    cached: bool | None = None,
    catalogue_note: str | None = None,
) -> dict[str, Any]:
    meta = ResponseMeta(
        source=source,
        last_updated=last_updated or utc_iso_now(),
        source_url=source_url,
        verification_status=verification_status,
        data_type=data_type,
        cached=cached,
        catalogue_note=catalogue_note,
    )
    return {
        "success": True,
        "data": data,
        "meta": meta.model_dump(exclude_none=True),
    }
