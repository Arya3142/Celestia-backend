"""Tests for NASA mission catalogue filtering, search, pagination, and detail."""

from __future__ import annotations


def test_list_missions_pagination(client):
    resp = client.get("/api/missions?page=1&limit=5")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert len(body["data"]) == 5
    meta = body["meta"]
    assert meta["page"] == 1
    assert meta["limit"] == 5
    assert meta["total"] >= 15
    assert meta["total_pages"] >= 3
    assert "Curated" in meta["catalogue_note"]


def test_filter_missions_by_destination_and_status(client):
    resp = client.get("/api/missions?destination=mars&status=Active")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    ids = {m["id"] for m in body["data"]}
    assert "perseverance" in ids
    assert "curiosity" in ids


def test_search_missions(client):
    resp = client.get("/api/missions?search=voyager")
    assert resp.status_code == 200
    body = resp.json()
    ids = {m["id"] for m in body["data"]}
    assert {"voyager-1", "voyager-2"}.issubset(ids)


def test_get_mission_detail_and_404(client):
    ok = client.get("/api/missions/new-horizons")
    assert ok.status_code == 200
    assert ok.json()["data"]["name"] == "New Horizons"

    missing = client.get("/api/missions/nonexistent-mission")
    assert missing.status_code == 404
    assert missing.json()["success"] is False
