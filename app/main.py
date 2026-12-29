"""Celestia FastAPI application factory and ASGI entry point.

Official tagline: Explore. Design. Simulate. Discover.
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api import (
    dwarf_planets,
    games,
    health,
    missions,
    nasa,
    planets,
    results,
    simulations,
)
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.core.security import SESSION_HEADER_NAME
from app.database.connection import dispose_db, init_db
from app.middleware.rate_limit import RateLimitMiddleware
from app.middleware.request_id import RequestContextMiddleware
from app.services.nasa_service import NasaService

logger = get_logger(__name__)


def create_app(settings_override: Settings | None = None) -> FastAPI:
    settings = settings_override or get_settings()
    configure_logging(settings.LOG_LEVEL)

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI):
        logger.info(
            "Starting Celestia backend",
            extra={
                "environment": settings.ENVIRONMENT,
                "version": settings.APP_VERSION,
                "nasa_key_mode": "demo" if settings.using_demo_nasa_key else "configured",
            },
        )
        init_db(settings)
        app_instance.state.nasa_service = NasaService(settings)
        try:
            yield
        finally:
            await app_instance.state.nasa_service.close()
            dispose_db()
            logger.info("Celestia backend shut down cleanly")

    app = FastAPI(
        title=settings.APP_NAME,
        description=f"{settings.APP_TAGLINE} — Standalone educational space exploration API.",
        version=settings.APP_VERSION,
        debug=False,
        docs_url="/docs" if not settings.is_production else None,
        redoc_url="/redoc" if not settings.is_production else None,
        openapi_url="/openapi.json" if not settings.is_production else None,
        lifespan=lifespan,
    )

    app.state.settings = settings
    app.state.nasa_service = NasaService(settings)

    # Trusted host protection
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.trusted_hosts)

    # Rate limiting and request context/security headers
    app.add_middleware(RateLimitMiddleware, settings=settings)
    app.add_middleware(RequestContextMiddleware, settings=settings)

    # Strict CORS allowlist (never wildcard in production).
    # Added last so it is outermost and also covers 413/429 responses.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Accept", "X-Request-ID", SESSION_HEADER_NAME],
        expose_headers=["X-Request-ID", "X-RateLimit-Limit", "X-RateLimit-Remaining", SESSION_HEADER_NAME],
        max_age=600,
    )

    register_exception_handlers(app)

    # Exact API contract routes
    app.include_router(health.router, prefix="/api")
    app.include_router(planets.router, prefix="/api")
    app.include_router(dwarf_planets.router, prefix="/api")
    app.include_router(missions.router, prefix="/api")
    app.include_router(nasa.router, prefix="/api")
    app.include_router(games.router, prefix="/api")
    app.include_router(simulations.router, prefix="/api")
    app.include_router(results.router, prefix="/api")

    return app


app = create_app()
