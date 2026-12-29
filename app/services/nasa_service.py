"""Async NASA Open APIs integration service with pooling, caching, retries, and provenance.

Verified official endpoints (checked December 2026):
- APOD (primary): https://api.nasa.gov/planetary/apod (NASA_API_KEY / DEMO_KEY)
- APOD (official fallback): https://science.nasa.gov/wp-json/wp/v2/apod-basic (keyless)
- Images & Video Library: https://images-api.nasa.gov/search (keyless)
- NeoWs Feed: https://api.nasa.gov/neo/rest/v1/feed (max 7-day range)
- EPIC Natural Imagery: https://epic.gsfc.nasa.gov/api/natural (keyless)
- EONET v3 Events: https://eonet.gsfc.nasa.gov/api/v3/events (keyless)
- DONKI Space Weather: https://ccmc.gsfc.nasa.gov/DONKI-API/get/{type} (keyless)
"""

from __future__ import annotations

import asyncio
import time
from collections import OrderedDict
from datetime import date, datetime, timedelta, timezone
from typing import Any

import httpx

from app.core.config import Settings
from app.core.exceptions import ExternalServiceUnavailableError, ValidationDomainError
from app.core.logging import get_logger
from app.core.security import is_safe_external_url

logger = get_logger(__name__)

_ALLOWED_DONKI_TYPES = frozenset({"FLR", "CME", "GST", "IPS", "SEP"})


def _utc_iso_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class BoundedTTLCache:
    """Thread/async-friendly bounded in-memory TTL cache to respect NASA rate limits."""

    def __init__(self, max_entries: int = 256) -> None:
        self._max_entries = max_entries
        self._store: OrderedDict[str, tuple[float, Any, str]] = OrderedDict()

    def get(self, key: str) -> tuple[Any, str] | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        expires_at, value, stored_at = entry
        if time.monotonic() >= expires_at:
            self._store.pop(key, None)
            return None
        self._store.move_to_end(key)
        return value, stored_at

    def set(self, key: str, value: Any, ttl_seconds: int) -> str:
        stored_at = _utc_iso_now()
        expires_at = time.monotonic() + max(1, ttl_seconds)
        self._store[key] = (expires_at, value, stored_at)
        self._store.move_to_end(key)
        while len(self._store) > self._max_entries:
            self._store.popitem(last=False)
        return stored_at

    def clear(self) -> None:
        self._store.clear()


class NasaService:
    """Server-side client for official NASA APIs. Never leaks NASA_API_KEY."""

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self.settings = settings
        self._external_client = client
        self._owned_client: httpx.AsyncClient | None = None
        self._cache = BoundedTTLCache(max_entries=settings.NASA_CACHE_MAX_ENTRIES)

    async def _get_client(self) -> httpx.AsyncClient:
        if self._external_client is not None:
            return self._external_client
        if self._owned_client is None or self._owned_client.is_closed:
            limits = httpx.Limits(max_keepalive_connections=10, max_connections=20)
            timeout = httpx.Timeout(self.settings.NASA_TIMEOUT_SECONDS, connect=5.0)
            self._owned_client = httpx.AsyncClient(
                limits=limits,
                timeout=timeout,
                follow_redirects=True,
                headers={"User-Agent": "Celestia-Educational-API/1.0"},
            )
        return self._owned_client

    async def close(self) -> None:
        if self._owned_client is not None and not self._owned_client.is_closed:
            await self._owned_client.aclose()
            self._owned_client = None

    async def _fetch_json(
        self,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        source_label: str,
    ) -> Any:
        client = await self._get_client()
        attempts = self.settings.NASA_MAX_RETRIES + 1
        last_error: str = "Unknown upstream error"

        for attempt in range(attempts):
            try:
                response = await client.get(url, params=params)
                if response.status_code == 429:
                    logger.warning(
                        "NASA upstream rate limit hit",
                        extra={"source": source_label, "status_code": 429},
                    )
                    raise ExternalServiceUnavailableError(
                        message=f"{source_label} rate limit reached. Please retry later.",
                        code="EXTERNAL_RATE_LIMIT",
                    )
                if response.status_code >= 500:
                    last_error = f"HTTP {response.status_code}"
                    if attempt + 1 < attempts:
                        await asyncio.sleep(self.settings.NASA_RETRY_BACKOFF_SECONDS * (2**attempt))
                        continue
                    raise ExternalServiceUnavailableError(
                        message=f"{source_label} is temporarily unavailable (HTTP {response.status_code})."
                    )
                if response.status_code >= 400:
                    logger.warning(
                        "NASA upstream rejected request",
                        extra={"source": source_label, "status_code": response.status_code},
                    )
                    raise ExternalServiceUnavailableError(
                        message=f"{source_label} returned an unexpected status (HTTP {response.status_code})."
                    )

                try:
                    return response.json()
                except ValueError as exc:
                    raise ExternalServiceUnavailableError(
                        message=f"{source_label} returned an invalid JSON payload."
                    ) from exc

            except ExternalServiceUnavailableError:
                raise
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_error = type(exc).__name__
                logger.warning(
                    "NASA upstream network/timeout error",
                    extra={"source": source_label, "attempt": attempt + 1, "error_type": last_error},
                )
                if attempt + 1 < attempts:
                    await asyncio.sleep(self.settings.NASA_RETRY_BACKOFF_SECONDS * (2**attempt))
                    continue

        raise ExternalServiceUnavailableError(
            message=f"{source_label} is temporarily unavailable ({last_error})."
        )

    @staticmethod
    def _validate_iso_date(value: str | None, field_name: str) -> date | None:
        if value is None:
            return None
        try:
            return date.fromisoformat(value)
        except ValueError as exc:
            raise ValidationDomainError(f"Invalid {field_name}; expected YYYY-MM-DD.") from exc

    async def get_apod(self, target_date: str | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
        parsed_date = self._validate_iso_date(target_date, "date")
        if parsed_date and parsed_date > date.today():
            raise ValidationDomainError("APOD date cannot be in the future.")

        cache_key = f"apod:{parsed_date.isoformat() if parsed_date else 'latest'}"
        cached = self._cache.get(cache_key)
        if cached:
            payload, stored_at = cached
            return payload, {
                "source": payload["source_name"],
                "source_url": payload["source_url"],
                "last_updated": stored_at,
                "verification_status": "cached",
                "data_type": "cached_nasa_api",
                "cached": True,
            }

        params: dict[str, Any] = {"api_key": self.settings.NASA_API_KEY}
        if parsed_date:
            params["date"] = parsed_date.isoformat()

        data: dict[str, Any] | None = None
        try:
            raw = await self._fetch_json(
                self.settings.NASA_APOD_URL,
                params=params,
                source_label="NASA APOD API",
            )
            if isinstance(raw, dict) and raw.get("title"):
                retrieved_at = _utc_iso_now()
                media_url = raw.get("url")
                hd_url = raw.get("hdurl")
                data = {
                    "date": str(raw.get("date") or (parsed_date.isoformat() if parsed_date else "")),
                    "title": str(raw["title"]),
                    "explanation": str(raw.get("explanation") or ""),
                    "media_type": str(raw.get("media_type") or "image"),
                    "url": media_url if is_safe_external_url(media_url) else None,
                    "hdurl": hd_url if is_safe_external_url(hd_url) else None,
                    "copyright": raw.get("copyright"),
                    "credit": raw.get("credit"),
                    "source_name": "NASA APOD API",
                    "source_url": "https://api.nasa.gov/planetary/apod",
                    "retrieved_at": retrieved_at,
                    "verification_status": "live",
                }
        except ExternalServiceUnavailableError:
            # Official NASA Science APOD endpoint fallback (no fake data)
            logger.info("Attempting official NASA Science APOD fallback feed")

        if data is None:
            raw_list = await self._fetch_json(
                self.settings.NASA_APOD_SCIENCE_FALLBACK_URL,
                source_label="NASA Science APOD Feed",
            )
            if not isinstance(raw_list, list) or not raw_list:
                raise ExternalServiceUnavailableError(
                    message="NASA APOD data is temporarily unavailable from official endpoints."
                )
            chosen: dict[str, Any] | None = None
            if parsed_date:
                target_iso = parsed_date.isoformat()
                for entry in raw_list:
                    if isinstance(entry, dict) and str(entry.get("date", "")).startswith(target_iso):
                        chosen = entry
                        break
                if chosen is None:
                    raise ExternalServiceUnavailableError(
                        message=f"No APOD entry found for {target_iso} in the official NASA Science feed."
                    )
            else:
                chosen = raw_list[0] if isinstance(raw_list[0], dict) else None

            if not chosen or not chosen.get("title"):
                raise ExternalServiceUnavailableError(
                    message="NASA Science APOD feed returned an unexpected payload."
                )

            media_url = chosen.get("url")
            permalink = chosen.get("permalink")
            data = {
                "date": str(chosen.get("date") or ""),
                "title": str(chosen["title"]),
                "explanation": str(chosen.get("explanation") or ""),
                "media_type": str(chosen.get("media_type") or "image"),
                "url": media_url if is_safe_external_url(media_url) else None,
                "hdurl": None,
                "copyright": chosen.get("copyright"),
                "credit": chosen.get("credit"),
                "source_name": "NASA Science APOD Feed",
                "source_url": permalink if is_safe_external_url(permalink) else self.settings.NASA_APOD_SCIENCE_FALLBACK_URL,
                "retrieved_at": _utc_iso_now(),
                "verification_status": "live",
            }

        stored_at = self._cache.set(cache_key, data, self.settings.NASA_CACHE_TTL_APOD_SECONDS)
        return data, {
            "source": data["source_name"],
            "source_url": data["source_url"],
            "last_updated": stored_at,
            "verification_status": "live",
            "data_type": "live_nasa_api",
            "cached": False,
        }

    async def search_images(
        self,
        *,
        search: str,
        page: int = 1,
        limit: int = 20,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        query = search.strip()
        if len(query) < 2:
            raise ValidationDomainError("Search query must be at least 2 characters long.")

        cache_key = f"images:{query.lower()}:{page}:{limit}"
        cached = self._cache.get(cache_key)
        if cached:
            payload, stored_at = cached
            return payload, {
                "source": "NASA Image and Video Library API",
                "source_url": "https://images-api.nasa.gov/",
                "last_updated": stored_at,
                "verification_status": "cached",
                "data_type": "cached_nasa_api",
                "cached": True,
                "page": page,
                "limit": limit,
                "total": payload["total_hits"],
                "total_pages": max(1, (payload["total_hits"] + limit - 1) // limit) if payload["total_hits"] else 0,
            }

        raw = await self._fetch_json(
            self.settings.NASA_IMAGES_URL,
            params={
                "q": query,
                "media_type": "image",
                "page": page,
                "page_size": limit,
            },
            source_label="NASA Image and Video Library API",
        )
        collection = raw.get("collection") if isinstance(raw, dict) else None
        if not isinstance(collection, dict):
            raise ExternalServiceUnavailableError(
                message="NASA Image and Video Library returned an unexpected schema."
            )

        raw_items = collection.get("items") or []
        metadata = collection.get("metadata") or {}
        total_hits = int(metadata.get("total_hits") or len(raw_items))

        items: list[dict[str, Any]] = []
        for item in raw_items[:limit]:
            if not isinstance(item, dict):
                continue
            data_list = item.get("data") or []
            entry = data_list[0] if data_list and isinstance(data_list[0], dict) else {}
            links = item.get("links") or []
            thumb = links[0].get("href") if links and isinstance(links[0], dict) else None
            nasa_id = str(entry.get("nasa_id") or "")
            if not nasa_id:
                continue
            manifest = item.get("href")
            items.append(
                {
                    "nasa_id": nasa_id,
                    "title": str(entry.get("title") or nasa_id),
                    "description": entry.get("description"),
                    "date_created": entry.get("date_created"),
                    "center": entry.get("center"),
                    "media_type": str(entry.get("media_type") or "image"),
                    "thumbnail_url": thumb if is_safe_external_url(thumb) else None,
                    "asset_manifest_url": manifest if is_safe_external_url(manifest) else None,
                    "source_url": f"https://images.nasa.gov/details/{nasa_id}",
                }
            )

        payload = {"query": query, "items": items, "total_hits": total_hits}
        stored_at = self._cache.set(cache_key, payload, self.settings.NASA_CACHE_TTL_IMAGES_SECONDS)
        return payload, {
            "source": "NASA Image and Video Library API",
            "source_url": "https://images-api.nasa.gov/",
            "last_updated": stored_at,
            "verification_status": "live",
            "data_type": "live_nasa_api",
            "cached": False,
            "page": page,
            "limit": limit,
            "total": total_hits,
            "total_pages": max(1, (total_hits + limit - 1) // limit) if total_hits else 0,
        }

    async def get_asteroids(
        self,
        *,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        today = date.today()
        start = self._validate_iso_date(start_date, "start_date") or today
        end = self._validate_iso_date(end_date, "end_date") or (start + timedelta(days=2))

        if end < start:
            raise ValidationDomainError("end_date must be on or after start_date.")
        if (end - start).days > 7:
            raise ValidationDomainError("NASA NeoWs feed supports a maximum range of 7 days.")

        cache_key = f"neows:{start.isoformat()}:{end.isoformat()}"
        cached = self._cache.get(cache_key)
        if cached:
            payload, stored_at = cached
            return payload, {
                "source": "NASA NeoWs API",
                "source_url": "https://api.nasa.gov/neo/rest/v1/feed",
                "last_updated": stored_at,
                "verification_status": "cached",
                "data_type": "cached_nasa_api",
                "cached": True,
            }

        raw = await self._fetch_json(
            self.settings.NASA_NEOWS_FEED_URL,
            params={
                "start_date": start.isoformat(),
                "end_date": end.isoformat(),
                "api_key": self.settings.NASA_API_KEY,
            },
            source_label="NASA NeoWs API",
        )
        neo_by_date = raw.get("near_earth_objects") if isinstance(raw, dict) else None
        if not isinstance(neo_by_date, dict):
            raise ExternalServiceUnavailableError(
                message="NASA NeoWs API returned an unexpected schema."
            )

        records: list[dict[str, Any]] = []
        for approach_date, objects in sorted(neo_by_date.items()):
            if not isinstance(objects, list):
                continue
            for obj in objects:
                if not isinstance(obj, dict):
                    continue
                diam = (obj.get("estimated_diameter") or {}).get("kilometers") or {}
                approaches = obj.get("close_approach_data") or []
                first_approach = approaches[0] if approaches and isinstance(approaches[0], dict) else {}
                vel = (first_approach.get("relative_velocity") or {}).get("kilometers_per_second")
                miss_km = (first_approach.get("miss_distance") or {}).get("kilometers")
                is_pha = obj.get("is_potentially_hazardous_asteroid")
                jpl_url = obj.get("nasa_jpl_url")
                records.append(
                    {
                        "id": str(obj.get("id") or ""),
                        "name": str(obj.get("name") or "Unknown Object"),
                        "absolute_magnitude_h": obj.get("absolute_magnitude_h"),
                        "estimated_diameter_min_km": diam.get("estimated_diameter_min"),
                        "estimated_diameter_max_km": diam.get("estimated_diameter_max"),
                        "is_potentially_hazardous_asteroid": bool(is_pha) if is_pha is not None else None,
                        "close_approach_date": first_approach.get("close_approach_date") or approach_date,
                        "relative_velocity_km_s": float(vel) if vel is not None else None,
                        "miss_distance_km": float(miss_km) if miss_km is not None else None,
                        "orbiting_body": first_approach.get("orbiting_body"),
                        "nasa_jpl_url": jpl_url if is_safe_external_url(jpl_url) else None,
                        "educational_classification_note": (
                            "Classification mirrors NASA CNEOS/NeoWs metadata directly; "
                            "Celestia never assigns independent hazard ratings."
                        ),
                    }
                )

        payload = {
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "element_count": int(raw.get("element_count") or len(records)),
            "asteroids": records,
        }
        stored_at = self._cache.set(cache_key, payload, self.settings.NASA_CACHE_TTL_ASTEROIDS_SECONDS)
        return payload, {
            "source": "NASA NeoWs API",
            "source_url": "https://api.nasa.gov/neo/rest/v1/feed",
            "last_updated": stored_at,
            "verification_status": "live",
            "data_type": "live_nasa_api",
            "cached": False,
        }

    async def get_earth_imagery(self, limit: int = 10) -> tuple[dict[str, Any], dict[str, Any]]:
        cache_key = f"epic:natural:{limit}"
        cached = self._cache.get(cache_key)
        if cached:
            payload, stored_at = cached
            return payload, {
                "source": "NASA EPIC API",
                "source_url": self.settings.NASA_EPIC_URL,
                "last_updated": stored_at,
                "verification_status": "cached",
                "data_type": "cached_nasa_api",
                "cached": True,
            }

        raw = await self._fetch_json(self.settings.NASA_EPIC_URL, source_label="NASA EPIC API")
        if not isinstance(raw, list):
            raise ExternalServiceUnavailableError(message="NASA EPIC API returned an unexpected schema.")

        images: list[dict[str, Any]] = []
        for entry in raw[:limit]:
            if not isinstance(entry, dict):
                continue
            obs_date = str(entry.get("date") or "")
            image_name = str(entry.get("image") or "")
            if len(obs_date) < 10 or not image_name:
                continue
            yyyy, mm, dd = obs_date[:4], obs_date[5:7], obs_date[8:10]
            archive_url = f"{self.settings.NASA_EPIC_ARCHIVE_BASE}/{yyyy}/{mm}/{dd}/png/{image_name}.png"
            images.append(
                {
                    "identifier": str(entry.get("identifier") or image_name),
                    "caption": str(entry.get("caption") or "DSCOVR EPIC natural-color Earth image"),
                    "date": obs_date,
                    "image_name": image_name,
                    "image_url": archive_url,
                    "centroid_coordinates": entry.get("centroid_coordinates"),
                    "source_url": self.settings.NASA_EPIC_URL,
                }
            )

        payload = {"collection": "natural", "count": len(images), "images": images}
        stored_at = self._cache.set(cache_key, payload, self.settings.NASA_CACHE_TTL_EPIC_SECONDS)
        return payload, {
            "source": "NASA EPIC API",
            "source_url": self.settings.NASA_EPIC_URL,
            "last_updated": stored_at,
            "verification_status": "live",
            "data_type": "live_nasa_api",
            "cached": False,
        }

    async def get_earth_events(
        self,
        *,
        status: str = "open",
        limit: int = 20,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        normalized_status = status.strip().lower()
        if normalized_status not in {"open", "closed", "all"}:
            raise ValidationDomainError("status must be one of: open, closed, all.")

        cache_key = f"eonet:{normalized_status}:{limit}"
        cached = self._cache.get(cache_key)
        if cached:
            payload, stored_at = cached
            return payload, {
                "source": "NASA EONET v3 API",
                "source_url": self.settings.NASA_EONET_URL,
                "last_updated": stored_at,
                "verification_status": "cached",
                "data_type": "cached_nasa_api",
                "cached": True,
            }

        params: dict[str, Any] = {"limit": limit}
        if normalized_status != "all":
            params["status"] = normalized_status

        raw = await self._fetch_json(
            self.settings.NASA_EONET_URL,
            params=params,
            source_label="NASA EONET v3 API",
        )
        raw_events = raw.get("events") if isinstance(raw, dict) else None
        if not isinstance(raw_events, list):
            raise ExternalServiceUnavailableError(message="NASA EONET v3 API returned an unexpected schema.")

        events: list[dict[str, Any]] = []
        for ev in raw_events:
            if not isinstance(ev, dict):
                continue
            geometries = ev.get("geometry") or []
            latest_geo = geometries[-1] if geometries and isinstance(geometries[-1], dict) else {}
            cats = [
                str(c.get("title"))
                for c in (ev.get("categories") or [])
                if isinstance(c, dict) and c.get("title")
            ]
            src_urls = [
                str(s.get("url"))
                for s in (ev.get("sources") or [])
                if isinstance(s, dict) and is_safe_external_url(s.get("url"))
            ]
            link = ev.get("link")
            events.append(
                {
                    "id": str(ev.get("id") or ""),
                    "title": str(ev.get("title") or "Natural Event"),
                    "description": ev.get("description"),
                    "categories": cats,
                    "closed": ev.get("closed"),
                    "latest_date": latest_geo.get("date"),
                    "coordinates": latest_geo.get("coordinates"),
                    "source_urls": src_urls,
                    "link": link if is_safe_external_url(link) else self.settings.NASA_EONET_URL,
                }
            )

        payload = {"status": normalized_status, "count": len(events), "events": events}
        stored_at = self._cache.set(cache_key, payload, self.settings.NASA_CACHE_TTL_EONET_SECONDS)
        return payload, {
            "source": "NASA EONET v3 API",
            "source_url": self.settings.NASA_EONET_URL,
            "last_updated": stored_at,
            "verification_status": "live",
            "data_type": "live_nasa_api",
            "cached": False,
        }

    async def get_space_weather(
        self,
        *,
        event_type: str = "CME",
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        normalized_type = event_type.strip().upper()
        if normalized_type not in _ALLOWED_DONKI_TYPES:
            raise ValidationDomainError(
                f"Unsupported space weather event type '{event_type}'. Allowed: {sorted(_ALLOWED_DONKI_TYPES)}."
            )

        today = date.today()
        end = self._validate_iso_date(end_date, "end_date") or today
        start = self._validate_iso_date(start_date, "start_date") or (end - timedelta(days=7))
        if end < start:
            raise ValidationDomainError("end_date must be on or after start_date.")
        if (end - start).days > 31:
            raise ValidationDomainError("Space weather query range cannot exceed 31 days.")

        endpoint_url = f"{self.settings.NASA_DONKI_BASE_URL}/{normalized_type}"
        cache_key = f"donki:{normalized_type}:{start.isoformat()}:{end.isoformat()}"
        cached = self._cache.get(cache_key)
        if cached:
            payload, stored_at = cached
            return payload, {
                "source": "NASA CCMC DONKI API",
                "source_url": endpoint_url,
                "last_updated": stored_at,
                "verification_status": "cached",
                "data_type": "cached_nasa_api",
                "cached": True,
            }

        raw = await self._fetch_json(
            endpoint_url,
            params={"startDate": start.isoformat(), "endDate": end.isoformat()},
            source_label="NASA CCMC DONKI API",
        )
        if not isinstance(raw, list):
            raise ExternalServiceUnavailableError(message="NASA DONKI API returned an unexpected schema.")

        events: list[dict[str, Any]] = []
        for row in raw[:50]:
            if not isinstance(row, dict):
                continue
            event_id = (
                row.get("flrID")
                or row.get("activityID")
                or row.get("gstID")
                or row.get("sepID")
                or row.get("catalog")
                or "unknown"
            )
            link = row.get("link")
            events.append(
                {
                    "event_type": normalized_type,
                    "event_id": str(event_id),
                    "start_time": row.get("startTime") or row.get("beginTime") or row.get("eventTime"),
                    "peak_time": row.get("peakTime"),
                    "class_type": row.get("classType"),
                    "note": row.get("note"),
                    "link": link if is_safe_external_url(link) else None,
                }
            )

        payload = {
            "event_type": normalized_type,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "count": len(events),
            "events": events,
        }
        stored_at = self._cache.set(cache_key, payload, self.settings.NASA_CACHE_TTL_DONKI_SECONDS)
        return payload, {
            "source": "NASA CCMC DONKI API",
            "source_url": endpoint_url,
            "last_updated": stored_at,
            "verification_status": "live",
            "data_type": "live_nasa_api",
            "cached": False,
        }
