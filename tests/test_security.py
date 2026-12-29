"""Security tests: CORS, cookies, CSRF origin enforcement, session revocation, and isolation."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.core.security import is_safe_external_url, redact_url_secrets


def test_production_config_forbids_wildcards_insecure_cookies_and_debug():
    with pytest.raises(ValidationError):
        Settings(ENVIRONMENT="production", DEBUG=False, FRONTEND_ORIGINS="*")

    with pytest.raises(ValidationError):
        Settings(
            ENVIRONMENT="production",
            DEBUG=False,
            FRONTEND_ORIGINS="https://*.celestia.example.com",
        )

    with pytest.raises(ValidationError):
        Settings(ENVIRONMENT="production", DEBUG=False, FRONTEND_ORIGINS="")

    with pytest.raises(ValidationError):
        Settings(
            ENVIRONMENT="production",
            DEBUG=False,
            FRONTEND_ORIGINS="https://celestia.example.com",
            SESSION_COOKIE_SECURE=False,
        )

    with pytest.raises(ValidationError):
        Settings(
            ENVIRONMENT="development",
            DEBUG=False,
            FRONTEND_ORIGINS="http://localhost:3000",
            SESSION_COOKIE_SAMESITE="none",
            SESSION_COOKIE_SECURE=False,
        )

    with pytest.raises(ValidationError):
        Settings(
            ENVIRONMENT="production",
            DEBUG=True,
            FRONTEND_ORIGINS="https://celestia.example.com",
        )

    legacy = Settings(
        ENVIRONMENT="production",
        DEBUG=False,
        ALLOWED_ORIGINS="https://celestia.example.com/",
    )
    assert legacy.cors_origins == ["https://celestia.example.com"]
    assert legacy.SESSION_COOKIE_SECURE is True
    assert legacy.SESSION_COOKIE_SAMESITE == "none"


@pytest.mark.parametrize(
    "origin",
    [
        "http://localhost:3000",
        "http://localhost:5173",
        "https://celestia.example.com",
    ],
)
@pytest.mark.parametrize("method", ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
def test_cors_preflight_allows_configured_origins_credentials_methods_and_headers(
    client, origin, method
):
    resp = client.options(
        "/api/planets",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": method,
            "Access-Control-Request-Headers": "Content-Type, Authorization",
        },
    )
    assert resp.status_code == 200
    assert resp.headers.get("access-control-allow-origin") == origin
    assert resp.headers.get("access-control-allow-credentials") == "true"
    allowed_methods = {
        m.strip().upper()
        for m in (resp.headers.get("access-control-allow-methods") or "").split(",")
        if m.strip()
    }
    assert {"GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"}.issubset(allowed_methods)
    allowed_headers = {
        h.strip().lower()
        for h in (resp.headers.get("access-control-allow-headers") or "").split(",")
        if h.strip()
    }
    assert {"content-type", "authorization"}.issubset(allowed_headers)


def test_cors_preflight_and_csrf_block_unknown_origin(client):
    blocked = client.options(
        "/api/planets",
        headers={
            "Origin": "https://evil.example.org",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type, Authorization",
        },
    )
    assert blocked.headers.get("access-control-allow-origin") is None

    csrf = client.post(
        "/api/session",
        headers={"Origin": "https://evil.example.org"},
    )
    assert csrf.status_code == 403


def test_security_headers_present(client):
    resp = client.get("/api/health")
    assert resp.headers.get("x-content-type-options") == "nosniff"
    assert resp.headers.get("x-frame-options") == "DENY"
    assert resp.headers.get("referrer-policy") == "strict-origin-when-cross-origin"


def test_cookie_session_lifecycle_revocation_and_cross_user_isolation(client):
    # User A submits attempt -> receives HttpOnly cookie (never in JSON body)
    attempt_a = client.post(
        "/api/games/planet-identification/attempts",
        json={"difficulty": "easy", "answers": {"pi-easy-1": "venus"}},
    )
    assert attempt_a.status_code == 201
    set_cookie = attempt_a.headers.get("set-cookie", "").lower()
    assert "celestia_session=" in set_cookie
    assert "httponly" in set_cookie
    assert "session_token" not in attempt_a.json()["meta"]
    attempt_id_a = attempt_a.json()["data"]["attempt_id"]

    saved = client.post(
        "/api/results",
        json={"result_type": "game", "source_record_id": attempt_id_a},
    )
    assert saved.status_code == 201
    result_id = saved.json()["data"]["id"]

    # User B uses a separate cookie jar / client
    # No context manager: a second lifespan would dispose the shared DB engine on exit
    client_b = TestClient(client.app)
    client_b.post("/api/session")
    assert client_b.get(f"/api/results/{result_id}").status_code == 403
    assert client_b.delete(f"/api/results/{result_id}").status_code == 403

    # User A can read, delete, and revoke their own session
    assert client.get(f"/api/results/{result_id}").status_code == 200
    assert client.delete(f"/api/results/{result_id}").status_code == 200

    revoked = client.post("/api/session/revoke")
    assert revoked.status_code == 200
    assert revoked.json()["data"]["revoked"] is True
    assert client.get("/api/session").json()["data"]["authenticated"] is False


def test_secret_redaction_and_url_safety():
    raw = (
        "GET https://api.nasa.gov/planetary/apod?api_key=SECRET123 "
        "Cookie: celestia_session=TOK999 on postgresql+psycopg://admin:pw99@host/db"
    )
    cleaned = redact_url_secrets(raw)
    assert "SECRET123" not in cleaned
    assert "TOK999" not in cleaned
    assert "pw99" not in cleaned
    assert "[REDACTED]" in cleaned

    assert not is_safe_external_url("javascript:alert(1)")
    assert not is_safe_external_url("https://nasa.gov/\r\nX-Injected: true")
    assert is_safe_external_url("https://images-assets.nasa.gov/image/PIA15162/PIA15162~medium.jpg")
