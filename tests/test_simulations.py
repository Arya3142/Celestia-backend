"""Tests for main educational mission simulation engine and owner scoping."""

from __future__ import annotations

from app.core.security import SESSION_HEADER_NAME


def test_create_and_fetch_simulation_with_session_ownership(client):
    payload = {
        "mission_name": "Ares Pathfinder",
        "destination": "mars",
        "scientific_objectives": ["Search for subsurface ice"],
        "spacecraft": "small-orbiter",
        "instruments": ["camera", "spectrometer"],
        "power_system": "solar-high-eff",
        "comms_system": "xband-medium",
        "fictional_budget": 120,
        "selected_resources": {},
    }
    created = client.post("/api/simulations", json=payload)
    assert created.status_code == 201
    token = created.headers[SESSION_HEADER_NAME]
    sim_id = created.json()["data"]["simulation_id"]
    assert created.json()["data"]["outcome"] == "Success"

    fetched = client.get(f"/api/simulations/{sim_id}", headers={SESSION_HEADER_NAME: token})
    assert fetched.status_code == 200
    assert fetched.json()["data"]["simulation_id"] == sim_id

    # Missing header is rejected
    denied = client.get(f"/api/simulations/{sim_id}")
    assert denied.status_code == 403


def test_outer_planet_solar_panel_triggers_critical_warning(client):
    payload = {
        "mission_name": "Juno Solar Test",
        "destination": "jupiter",
        "scientific_objectives": ["Map magnetic field"],
        "spacecraft": "small-orbiter",
        "instruments": ["magnetometer"],
        "power_system": "solar-standard",
        "comms_system": "xband-medium",
        "fictional_budget": 100,
    }
    created = client.post("/api/simulations", json=payload)
    assert created.status_code == 201
    data = created.json()["data"]
    assert data["outcome"] != "Success"
    assert any(ev["severity"] == "critical" for ev in data["events"])
