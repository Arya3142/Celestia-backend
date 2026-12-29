"""Tests for planets and dwarf planets endpoints."""

from __future__ import annotations


def test_list_planets_returns_all_eight(client):
    resp = client.get("/api/planets")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    names = [p["name"] for p in body["data"]]
    assert names == [
        "Mercury",
        "Venus",
        "Earth",
        "Mars",
        "Jupiter",
        "Saturn",
        "Uranus",
        "Neptune",
    ]


def test_get_planet_includes_related_missions(client):
    resp = client.get("/api/planets/mars")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["name"] == "Mars"
    assert body["data"]["gravity_m_s2"] == 3.7
    mission_ids = [m["id"] for m in body["data"]["related_missions"]]
    assert "perseverance" in mission_ids
    assert "curiosity" in mission_ids


def test_get_unknown_planet_returns_404(client):
    resp = client.get("/api/planets/krypton")
    assert resp.status_code == 404
    body = resp.json()
    assert body["success"] is False
    assert body["error"]["code"] == "RESOURCE_NOT_FOUND"


def test_list_dwarf_planets_returns_five(client):
    resp = client.get("/api/dwarf-planets")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    names = {d["name"] for d in body["data"]}
    assert names == {"Ceres", "Pluto", "Haumea", "Makemake", "Eris"}
