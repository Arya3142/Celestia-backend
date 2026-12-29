"""Tests for all 6 educational mini-games and server-side scoring rules."""

from __future__ import annotations


def test_list_six_games_and_omit_answer_keys(client):
    resp = client.get("/api/games")
    assert resp.status_code == 200
    games = resp.json()["data"]
    assert len(games) == 6

    q_resp = client.get("/api/games/planet-identification/questions?difficulty=easy")
    assert q_resp.status_code == 200
    for q in q_resp.json()["data"]:
        assert "answer_key" not in q


def test_planet_quiz_rejects_client_supplied_score(client):
    resp = client.post(
        "/api/games/planet-identification/attempts",
        json={"difficulty": "easy", "answers": {"pi-easy-1": "venus"}, "score": 999},
    )
    assert resp.status_code == 422
    assert resp.json()["success"] is False


def test_planet_quiz_server_scores_answers(client):
    resp = client.post(
        "/api/games/planet-identification/attempts",
        json={
            "difficulty": "easy",
            "answers": {"pi-easy-1": "venus", "pi-easy-2": "jupiter"},
        },
    )
    assert resp.status_code == 201
    data = resp.json()["data"]
    assert data["server_score"] == 50
    assert data["max_possible_score"] == 50
    assert data["passed"] is True


def test_mars_rover_navigation_blocks_obstacle(client):
    resp = client.post(
        "/api/games/mars-rover-navigation/attempts",
        json={"difficulty": "easy", "moves": ["E", "S"]},  # hits boulder (1,1)
    )
    assert resp.status_code == 201
    data = resp.json()["data"]
    assert data["passed"] is False
    assert "boulder" in data["evaluation"]["blocked_reason"].lower()


def test_mars_rover_navigation_succeeds_with_all_samples(client):
    # Path: (0,0)->S->(0,1)->S->(0,2)[sample]->S->(0,3)->E->(1,3)->E->(2,3)->E->(3,3)[sample]->E->(4,3)->S->(4,4)[goal]
    moves = ["S", "S", "S", "E", "E", "E", "E", "S"]
    resp = client.post(
        "/api/games/mars-rover-navigation/attempts",
        json={"difficulty": "easy", "moves": moves},
    )
    assert resp.status_code == 201
    data = resp.json()["data"]
    assert data["passed"] is True
    assert data["server_score"] >= 85


def test_mission_budget_validation_enforces_limit(client):
    over_budget = client.post(
        "/api/games/mission-budget-challenge/attempts",
        json={
            "difficulty": "easy",
            "budget_design": {
                "spacecraft_id": "flagship-orbiter",
                "power_id": "mmrtg-nuclear",
                "comms_id": "kaband-high",
                "instrument_ids": ["hi-res-camera", "spectrometer"],
            },
        },
    )
    assert over_budget.status_code == 201
    assert over_budget.json()["data"]["passed"] is False
    assert over_budget.json()["data"]["evaluation"]["compatibility_issues"]


def test_communication_rescue_and_mission_match(client):
    comm_resp = client.post(
        "/api/games/deep-space-communication-rescue/attempts",
        json={
            "difficulty": "easy",
            "selected_packets": ["safe-mode-health", "sample-cache-log", "spectrometer-burst"],
        },
    )
    assert comm_resp.status_code == 201
    assert comm_resp.json()["data"]["passed"] is True
    assert comm_resp.json()["data"]["server_score"] == 100

    match_resp = client.post(
        "/api/games/solar-system-mission-match/attempts",
        json={
            "difficulty": "easy",
            "matches": {
                "new-horizons": "pluto",
                "dawn": "ceres",
                "cassini-huygens": "saturn",
                "perseverance": "mars",
            },
        },
    )
    assert match_resp.status_code == 201
    assert match_resp.json()["data"]["server_score"] == 100
