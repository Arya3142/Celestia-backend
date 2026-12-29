"""Domain exceptions and consistent FastAPI exception handlers."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError

from app.core.logging import get_logger

logger = get_logger(__name__)


class CelestiaError(Exception):
    """Base application exception mapped to a consistent error response envelope."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


class NotFoundError(CelestiaError):
    def __init__(self, message: str = "The requested resource was not found.") -> None:
        super().__init__("RESOURCE_NOT_FOUND", message, status.HTTP_404_NOT_FOUND)


class ValidationDomainError(CelestiaError):
    def __init__(self, message: str) -> None:
        super().__init__("VALIDATION_ERROR", message, status.HTTP_422_UNPROCESSABLE_ENTITY)


class ForbiddenError(CelestiaError):
    def __init__(
        self,
        message: str = "You do not have permission to access this resource.",
    ) -> None:
        super().__init__("ACCESS_DENIED", message, status.HTTP_403_FORBIDDEN)


class RateLimitError(CelestiaError):
    def __init__(
        self,
        message: str = "Rate limit exceeded. Please retry after a short wait.",
    ) -> None:
        super().__init__("RATE_LIMIT_EXCEEDED", message, status.HTTP_429_TOO_MANY_REQUESTS)


class ExternalServiceUnavailableError(CelestiaError):
    def __init__(
        self,
        message: str = "The requested scientific data is temporarily unavailable.",
        code: str = "EXTERNAL_SERVICE_UNAVAILABLE",
    ) -> None:
        super().__init__(code, message, status.HTTP_503_SERVICE_UNAVAILABLE)


class PayloadTooLargeError(CelestiaError):
    def __init__(self, message: str = "Request body exceeds the allowed size limit.") -> None:
        super().__init__("PAYLOAD_TOO_LARGE", message, status.HTTP_413_REQUEST_ENTITY_TOO_LARGE)


def error_envelope(code: str, message: str, status_code: int, request_id: str | None = None) -> JSONResponse:
    body: dict[str, object] = {
        "success": False,
        "error": {
            "code": code,
            "message": message,
        },
    }
    headers = {"X-Request-ID": request_id} if request_id else {}
    return JSONResponse(status_code=status_code, content=body, headers=headers)


def register_exception_handlers(app: FastAPI) -> None:
    """Attach safe exception handlers that never leak stack traces or internals."""

    @app.exception_handler(CelestiaError)
    async def handle_celestia_error(request: Request, exc: CelestiaError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        return error_envelope(exc.code, exc.message, exc.status_code, request_id)

    @app.exception_handler(HTTPException)
    async def handle_http_exception(request: Request, exc: HTTPException) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        code = "HTTP_ERROR"
        if exc.status_code == 404:
            code = "RESOURCE_NOT_FOUND"
        elif exc.status_code == 429:
            code = "RATE_LIMIT_EXCEEDED"
        elif exc.status_code == 403:
            code = "ACCESS_DENIED"
        message = exc.detail if isinstance(exc.detail, str) else "Request could not be processed."
        return error_envelope(code, message, exc.status_code, request_id)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        first = exc.errors()[0] if exc.errors() else {}
        loc = ".".join(str(p) for p in first.get("loc", []) if p != "body")
        msg = first.get("msg", "Invalid request input.")
        friendly = f"Invalid field '{loc}': {msg}" if loc else f"Invalid request: {msg}"
        return error_envelope(
            "VALIDATION_ERROR",
            friendly,
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            request_id,
        )

    @app.exception_handler(DataError)
    async def handle_data_error(request: Request, exc: DataError) -> JSONResponse:
        # e.g. NUL bytes, which PostgreSQL text columns reject
        request_id = getattr(request.state, "request_id", None)
        logger.warning("Database rejected input value", extra={"request_id": request_id, "path": request.url.path})
        return error_envelope(
            "VALIDATION_ERROR",
            "Request contains a value that cannot be processed.",
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            request_id,
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        logger.exception(
            "Unhandled server exception",
            extra={"request_id": request_id, "path": request.url.path},
        )
        return error_envelope(
            "INTERNAL_SERVER_ERROR",
            "An unexpected error occurred while processing the request.",
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            request_id,
        )
