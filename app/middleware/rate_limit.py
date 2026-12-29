"""Lightweight bounded in-memory sliding-window rate limiting middleware."""

from __future__ import annotations

import time
from collections import OrderedDict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.config import Settings
from app.core.exceptions import error_envelope


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Protects public endpoints and NASA upstream quota without paid dependencies.

    NOTE: In multi-instance Cloud Run deployments, pair this per-instance limiter
    with Cloud Armor or an external store for globally strict enforcement.
    """

    def __init__(self, app, settings: Settings, max_tracked_clients: int = 2048) -> None:
        super().__init__(app)
        self.settings = settings
        self.max_tracked_clients = max_tracked_clients
        self._buckets: OrderedDict[tuple[str, str], deque[float]] = OrderedDict()

    def _classify_route(self, path: str, method: str) -> tuple[str, int]:
        if path == "/api/health":
            return "health", max(120, self.settings.RATE_LIMIT_REQUESTS_PER_MINUTE * 2)
        if path.startswith("/api/nasa/"):
            return "nasa", self.settings.RATE_LIMIT_NASA_PER_MINUTE
        if method in {"POST", "PUT", "PATCH", "DELETE"}:
            return "write", self.settings.RATE_LIMIT_WRITE_PER_MINUTE
        return "read", self.settings.RATE_LIMIT_REQUESTS_PER_MINUTE

    def _client_key(self, request: Request) -> str:
        if self.settings.TRUST_PROXY_HEADERS:
            forwarded = request.headers.get("X-Forwarded-For", "")
            if forwarded:
                # Count from the right: entries further left are client-supplied and spoofable
                hops = [h.strip() for h in forwarded.split(",")]
                return hops[-min(self.settings.TRUSTED_PROXY_HOPS, len(hops))][:64]
        return (request.client.host if request.client else "unknown")[:64]

    async def dispatch(self, request: Request, call_next) -> Response:
        if not request.url.path.startswith("/api/") or request.method == "OPTIONS":
            return await call_next(request)

        bucket_name, limit = self._classify_route(request.url.path, request.method)
        client_ip = self._client_key(request)
        key = (client_ip, bucket_name)
        now = time.monotonic()
        window_start = now - 60.0

        dq = self._buckets.get(key)
        if dq is None:
            dq = deque()
            self._buckets[key] = dq
        else:
            self._buckets.move_to_end(key)

        while dq and dq[0] <= window_start:
            dq.popleft()

        if len(dq) >= limit:
            request_id = getattr(request.state, "request_id", None)
            resp = error_envelope(
                "RATE_LIMIT_EXCEEDED",
                "Too many requests. Please wait a moment and try again.",
                429,
                request_id,
            )
            resp.headers["Retry-After"] = "60"
            return resp

        dq.append(now)
        while len(self._buckets) > self.max_tracked_clients:
            self._buckets.popitem(last=False)

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(max(0, limit - len(dq)))
        return response
