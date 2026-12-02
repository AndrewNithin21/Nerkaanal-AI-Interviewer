"""RFC 9457 problem+json error responses (see docs/API_DOCUMENTATION.md §1.3, §7)."""

from http import HTTPStatus
from typing import Any

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import InterfaceError, OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException

PROBLEM_TYPE_BASE = "https://nerkaanal.dev/errors/"

# Generic HTTP status -> catalog code, for errors raised by the framework itself.
_STATUS_CODES = {
    400: "VALIDATION_ERROR",
    401: "UNAUTHENTICATED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "INVALID_STATE",
    429: "RATE_LIMITED",
    503: "SERVICE_UNAVAILABLE",
}

log = structlog.get_logger()


class ApiError(Exception):
    """An expected failure, rendered as a problem+json response."""

    def __init__(self, status: int, code: str, detail: str) -> None:
        super().__init__(detail)
        self.status, self.code, self.detail = status, code, detail


def problem_body(
    request: Request, status: int, code: str, detail: str | None = None, **extra: Any
) -> dict[str, Any]:
    return {
        "type": PROBLEM_TYPE_BASE + code.lower().replace("_", "-"),
        "title": HTTPStatus(status).phrase,
        "status": status,
        "code": code,
        "detail": detail,
        "request_id": getattr(request.state, "request_id", ""),
        **extra,
    }


def problem_response(
    request: Request, status: int, code: str, detail: str | None = None, **extra: Any
) -> JSONResponse:
    body = problem_body(request, status, code, detail, **extra)
    request_id = body["request_id"]
    # Set the header here too: 500s are rendered outside the request-ID middleware.
    return JSONResponse(
        body,
        status_code=status,
        media_type="application/problem+json",
        headers={"X-Request-ID": request_id} if request_id else None,
    )


async def _api_error(request: Request, exc: ApiError) -> JSONResponse:
    return problem_response(request, exc.status, exc.code, exc.detail)


async def _database_down(request: Request, exc: Exception) -> JSONResponse:
    log.error("database_unavailable", error=type(exc).__name__)
    return problem_response(
        request, 503, "SERVICE_UNAVAILABLE", "A required dependency is unavailable."
    )


async def _http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    code = _STATUS_CODES.get(exc.status_code, "HTTP_ERROR")
    detail = exc.detail if isinstance(exc.detail, str) else None
    return problem_response(request, exc.status_code, code, detail)


async def _validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = [
        {"loc": list(err.get("loc", ())), "msg": err.get("msg", ""), "type": err.get("type", "")}
        for err in exc.errors()
    ]
    return problem_response(
        request, 400, "VALIDATION_ERROR", "Request validation failed.", errors=errors
    )


async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
    log.exception("unhandled_exception", path=request.url.path)
    return problem_response(request, 500, "INTERNAL_ERROR", "An unexpected error occurred.")


def install_error_handlers(app: FastAPI) -> None:
    app.exception_handler(StarletteHTTPException)(_http_exception)
    app.exception_handler(RequestValidationError)(_validation_error)
    app.exception_handler(ApiError)(_api_error)
    for error in (OperationalError, InterfaceError, ConnectionError):
        app.exception_handler(error)(_database_down)
    app.exception_handler(Exception)(_unhandled)
