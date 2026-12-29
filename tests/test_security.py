"""Security tests covering CORS, production config guards, headers, and cross-user isolation."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.security import SESSION_HEADER_NAME, redact_url_secrets


def test_production_config_forbids_wildcard_cors_and_debug():
    with pytest.raises(ValidationError):
        Settings(ENVIRONMENT="production", DEBUG=False, ALLOWED_ORIGINS="*")

    with pytest.raises(ValidationError):
        Settings(
            ENVIRONMENT="production",
            DEBUG=True,
            ALLOWED_ORIGINS="https://celestia.example.com",
        )


def test_cors_allows_configured_origin_and_blocks_unknown(client):
    allowed = client.options(
        "/api/planets",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:3000"

    blocked = client.options(
        "/api/planets",
        headers={
            "Origin": "https://evil.example.org",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert blocked.headers.get("access-control-allow-origin") is None


def test_security_headers_present(client):
    resp = client.get("/api/health")
    assert resp.headers.get("x-content-type-options") == "nosniff"
    assert resp.headers.get("x-frame-options") == "DENY"
    assert resp.headers.get("referrer-policy") == "strict-origin-when-cross-origin"


def test_cross_session_result_access_blocked_and_delete_works(client):
    # User A creates a game attempt and persists a result
    attempt_a = client.post(
        "/api/games/planet-identification/attempts",
        json={"difficulty": "easy", "answers": {"pi-easy-1": "venus"}},
    )
    token_a = attempt_a.headers[SESSION_HEADER_NAME]
    attempt_id_a = attempt_a.json()["data"]["attempt_id"]

    saved = client.post(
        "/api/results",
        headers={SESSION_HEADER_NAME: token_a},
        json={"result_type": "game", "source_record_id": attempt_id_a},
    )
    assert saved.status_code == 201
    result_id = saved.json()["data"]["id"]

    # User B generates a separate session token
    attempt_b = client.post(
        "/api/games/planet-identification/attempts",
        json={"difficulty": "easy", "answers": {"pi-easy-1": "mars"}},
    )
    token_b = attempt_b.headers[SESSION_HEADER_NAME]

    # User B cannot read or delete User A's result
    assert client.get(f"/api/results/{result_id}", headers={SESSION_HEADER_NAME: token_b}).status_code == 403
    assert client.delete(f"/api/results/{result_id}", headers={SESSION_HEADER_NAME: token_b}).status_code == 403

    # User A can read and delete their own result
    assert client.get(f"/api/results/{result_id}", headers={SESSION_HEADER_NAME: token_a}).status_code == 200
    assert client.delete(f"/api/results/{result_id}", headers={SESSION_HEADER_NAME: token_a}).status_code == 200


def test_secret_redaction_strips_api_key_and_db_password():
    raw = "GET https://api.nasa.gov/planetary/apod?api_key=SECRET123 failed on postgresql+psycopg://admin:pw99@host/db"
    cleaned = redact_url_secrets(raw)
    assert "SECRET123" not in cleaned
    assert "pw99" not in cleaned
    assert "[REDACTED]" in cleaned
