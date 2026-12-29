"""Live NASA scientific data proxy routes (server-side key + caching)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_nasa_service
from app.services.nasa_service import NasaService

router = APIRouter(prefix="/nasa", tags=["NASA Live Data"])


@router.get("/apod")
async def get_apod(
    date: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    nasa: NasaService = Depends(get_nasa_service),
) -> dict:
    data, meta = await nasa.get_apod(target_date=date)
    return {"success": True, "data": data, "meta": meta}


@router.get("/images/search")
async def search_nasa_images(
    search: str = Query(..., min_length=2, max_length=120),
    page: int = Query(default=1, ge=1, le=50),
    limit: int = Query(default=12, ge=1, le=30),
    nasa: NasaService = Depends(get_nasa_service),
) -> dict:
    data, meta = await nasa.search_images(search=search, page=page, limit=limit)
    return {"success": True, "data": data, "meta": meta}


@router.get("/asteroids")
async def get_asteroids(
    start_date: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    end_date: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    nasa: NasaService = Depends(get_nasa_service),
) -> dict:
    data, meta = await nasa.get_asteroids(start_date=start_date, end_date=end_date)
    return {"success": True, "data": data, "meta": meta}


@router.get("/earth-imagery")
async def get_earth_imagery(
    limit: int = Query(default=10, ge=1, le=20),
    nasa: NasaService = Depends(get_nasa_service),
) -> dict:
    data, meta = await nasa.get_earth_imagery(limit=limit)
    return {"success": True, "data": data, "meta": meta}


@router.get("/events")
async def get_earth_events(
    status: str = Query(default="open", max_length=12),
    limit: int = Query(default=20, ge=1, le=50),
    nasa: NasaService = Depends(get_nasa_service),
) -> dict:
    data, meta = await nasa.get_earth_events(status=status, limit=limit)
    return {"success": True, "data": data, "meta": meta}


@router.get("/space-weather")
async def get_space_weather(
    type: str = Query(default="CME", max_length=8),
    start_date: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    end_date: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    nasa: NasaService = Depends(get_nasa_service),
) -> dict:
    data, meta = await nasa.get_space_weather(
        event_type=type,
        start_date=start_date,
        end_date=end_date,
    )
    return {"success": True, "data": data, "meta": meta}
