"""Tests for GET /api/health."""

from __future__ import annotations


def test_health_returns_healthy_envelope(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["status"] == "healthy"
    assert body["data"]["database"] == "connected"
    assert body["data"]["tagline"] == "Explore. Design. Simulate. Discover."
    assert "last_updated" in body["meta"]
    assert "X-Request-ID" in resp.headers
