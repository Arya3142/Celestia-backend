"""Shared pytest fixtures using an isolated SQLite database and mocked NASA client."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.database.base import Base
from app.database.connection import dispose_db, get_engine, get_session_factory, init_db
from app.database.seed import seed_all
from app.main import create_app


@pytest.fixture()
def test_settings(tmp_path) -> Settings:
    db_file = tmp_path / "celestia_test.sqlite3"
    return Settings(
        ENVIRONMENT="test",
        DEBUG=False,
        DATABASE_URL=f"sqlite:///{db_file}",
        ALLOWED_ORIGINS="http://localhost:3000,https://celestia.example.com",
        ALLOWED_HOSTS="localhost,127.0.0.1,testserver",
        NASA_API_KEY="TEST_PLACEHOLDER_KEY",
        SESSION_SIGNING_SECRET="test-signing-secret-value-at-least-32-chars",
        RATE_LIMIT_REQUESTS_PER_MINUTE=120,
        RATE_LIMIT_NASA_PER_MINUTE=60,
        RATE_LIMIT_WRITE_PER_MINUTE=60,
        NASA_MAX_RETRIES=1,
        NASA_RETRY_BACKOFF_SECONDS=0.1,
    )


@pytest.fixture()
def client(test_settings: Settings):
    init_db(test_settings)
    Base.metadata.create_all(bind=get_engine())
    factory = get_session_factory()
    with factory() as session:
        seed_all(session)

    app = create_app(settings_override=test_settings)
    app.dependency_overrides[get_settings] = lambda: test_settings

    with TestClient(app) as tc:
        yield tc

    dispose_db()
