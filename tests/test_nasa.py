"""Tests for NASA service integration using mocked HTTP transports (no live calls)."""

from __future__ import annotations

import httpx

from app.services.nasa_service import NasaService


def test_nasa_apod_success_and_caching(client, test_settings):
    calls = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        assert "api_key" in str(request.url)
        return httpx.Response(
            200,
            json={
                "date": "2026-12-28",
                "title": "Carina Cliffs",
                "explanation": "Star-forming region imaged by Webb.",
                "media_type": "image",
                "url": "https://apod.nasa.gov/apod/image/carina.jpg",
            },
        )

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    client.app.state.nasa_service = NasaService(test_settings, client=mock_client)

    r1 = client.get("/api/nasa/apod?date=2026-12-28")
    assert r1.status_code == 200
    assert r1.json()["data"]["title"] == "Carina Cliffs"
    assert r1.json()["meta"]["cached"] is False

    r2 = client.get("/api/nasa/apod?date=2026-12-28")
    assert r2.status_code == 200
    assert r2.json()["meta"]["cached"] is True
    assert calls["count"] == 1


def test_nasa_timeout_returns_503_explicit_error(client, test_settings):
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("simulated timeout")

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    client.app.state.nasa_service = NasaService(test_settings, client=mock_client)

    resp = client.get("/api/nasa/asteroids?start_date=2026-12-28&end_date=2026-12-29")
    assert resp.status_code == 503
    body = resp.json()
    assert body["success"] is False
    assert body["error"]["code"] == "EXTERNAL_SERVICE_UNAVAILABLE"


def test_nasa_rate_limit_429_is_handled_gracefully(client, test_settings):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"error": {"message": "OVER_RATE_LIMIT"}})

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    client.app.state.nasa_service = NasaService(test_settings, client=mock_client)

    resp = client.get("/api/nasa/events?status=open&limit=5")
    assert resp.status_code == 503
    body = resp.json()
    assert body["success"] is False
    assert body["error"]["code"] == "EXTERNAL_RATE_LIMIT"


def test_nasa_neows_rejects_range_over_7_days(client):
    resp = client.get("/api/nasa/asteroids?start_date=2026-12-01&end_date=2026-12-15")
    assert resp.status_code == 422
    assert resp.json()["success"] is False


def test_nasa_images_and_epic_and_donki_parsing(client, test_settings):
    def handler(request: httpx.Request) -> httpx.Response:
        host = request.url.host
        if host == "images-api.nasa.gov":
            return httpx.Response(
                200,
                json={
                    "collection": {
                        "metadata": {"total_hits": 1},
                        "items": [
                            {
                                "href": "https://images-assets.nasa.gov/image/as11/collection.json",
                                "data": [
                                    {
                                        "nasa_id": "as11-40-5874",
                                        "title": "Apollo 11 Bootprint",
                                        "media_type": "image",
                                    }
                                ],
                                "links": [{"href": "https://images-assets.nasa.gov/image/as11/thumb.jpg"}],
                            }
                        ],
                    }
                },
            )
        if host == "epic.gsfc.nasa.gov":
            return httpx.Response(
                200,
                json=[
                    {
                        "identifier": "20261223001751",
                        "caption": "Earth natural color",
                        "date": "2026-12-23 00:13:03",
                        "image": "epic_1b_20261223001751",
                        "centroid_coordinates": {"lat": 10.2, "lon": -45.1},
                    }
                ],
            )
        if host == "ccmc.gsfc.nasa.gov":
            return httpx.Response(
                200,
                json=[{"activityID": "2026-12-25T10:00:00-CME-001", "startTime": "2026-12-25T10:00Z"}],
            )
        return httpx.Response(404)

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    client.app.state.nasa_service = NasaService(test_settings, client=mock_client)

    img = client.get("/api/nasa/images/search?search=apollo")
    assert img.status_code == 200
    assert img.json()["data"]["items"][0]["nasa_id"] == "as11-40-5874"

    epic = client.get("/api/nasa/earth-imagery?limit=1")
    assert epic.status_code == 200
    assert epic.json()["data"]["images"][0]["image_url"].endswith("/2026/12/23/png/epic_1b_20261223001751.png")

    sw = client.get("/api/nasa/space-weather?type=CME&start_date=2026-12-20&end_date=2026-12-29")
    assert sw.status_code == 200
    assert sw.json()["data"]["count"] == 1
