"""FastAPI application factory. Run locally with `make api`."""

import logging
from collections.abc import Mapping

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from nerkaanal_api.errors import install_error_handlers
from nerkaanal_api.health import ReadinessCheck, default_checks
from nerkaanal_api.health import router as health_router
from nerkaanal_api.request_id import RequestIdMiddleware
from nerkaanal_api.settings import Settings, get_settings


def configure_logging(level: str) -> None:
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.dict_tracebacks,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.getLevelName(level.upper())),
    )


def create_app(
    settings: Settings | None = None,
    readiness_checks: Mapping[str, ReadinessCheck] | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(title="Nerkaanal AI API", version="0.0.0")
    app.state.readiness_checks = (
        readiness_checks if readiness_checks is not None else default_checks(settings)
    )

    install_error_handlers(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.web_origin],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )
    app.add_middleware(RequestIdMiddleware)  # added last = outermost, wraps CORS too
    app.include_router(health_router)
    return app
