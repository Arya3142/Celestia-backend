"""Regression tests for bugs found during debugging."""


def test_mission_query_avoids_distinct_on_json(client):
    r = client.get("/api/missions?destination=mars&limit=50")
    assert r.status_code == 200
    ids = [m["id"] for m in r.json()["data"]]
    assert ids and len(ids) == len(set(ids)) == r.json()["meta"]["total"]


def test_bad_budget_types_return_422(client):
    r = client.post("/api/games/mission-budget-challenge/attempts",
                    json={"budget_design": {"spacecraft_id": ["x"]}})
    assert r.status_code == 422


def test_duplicate_instruments_ignore_case(client):
    r = client.post("/api/simulations", json={
        "mission_name": "abc", "destination": "mars", "scientific_objectives": ["x"],
        "spacecraft": "small-orbiter", "instruments": ["camera", "Camera"],
        "power_system": "solar-high-eff", "comms_system": "xband-medium", "fictional_budget": 120})
    assert r.status_code == 422


def test_chunked_oversize_body_is_rejected(client):
    r = client.post("/api/simulations", content=iter([b" " * 100_000] * 3),
                    headers={"content-type": "application/json"})
    assert r.status_code == 413


def test_rate_limit_response_keeps_cors_and_ignores_spoofed_ip(client):
    for i in range(125):
        r = client.get("/api/games", headers={"Origin": "http://localhost:3000",
                                              "X-Forwarded-For": f"10.0.0.{i}, 203.0.113.1"})
    assert r.status_code == 429
    assert r.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_docs_page_is_not_blocked_by_csp(client):
    r = client.get("/docs")
    assert r.status_code == 200
    assert "content-security-policy" not in r.headers
