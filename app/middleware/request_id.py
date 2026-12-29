"""Request ID, security headers, and bounded request body size middleware."""

from __future__ import annotations

import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.config import Settings
from app.core.exceptions import error_envelope
from app.core.security import build_security_headers


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Assigns correlation IDs, enforces max body size, and adds security headers."""

    def __init__(self, app, settings: Settings) -> None:
        super().__init__(app)
        self.settings = settings

    async def dispatch(self, request: Request, call_next) -> Response:
        incoming_id = request.headers.get("X-Request-ID", "").strip()
        request_id = incoming_id[:64] if incoming_id and incoming_id.replace("-", "").isalnum() else str(uuid.uuid4())
        request.state.request_id = request_id

        # Enforce request body size limit before parsing
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                if int(content_length) > self.settings.MAX_REQUEST_BODY_BYTES:
                    return error_envelope(
                        "PAYLOAD_TOO_LARGE",
                        "Request payload exceeds the maximum allowed size.",
                        413,
                        request_id,
                    )
            except ValueError:
                return error_envelope("VALIDATION_ERROR", "Invalid Content-Length header.", 400, request_id)

        elif request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            # Chunked requests have no Content-Length, so count bytes while reading.
            body = bytearray()
            async for chunk in request.stream():
                body.extend(chunk)
                if len(body) > self.settings.MAX_REQUEST_BODY_BYTES:
                    return error_envelope(
                        "PAYLOAD_TOO_LARGE",
                        "Request payload exceeds the maximum allowed size.",
                        413,
                        request_id,
                    )
            request._body = bytes(body)

        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        for header, value in build_security_headers(self.settings, request.url.path).items():
            response.headers.setdefault(header, value)
        return response
