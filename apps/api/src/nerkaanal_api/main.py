"""FastAPI application factory. Run locally with `make api`."""

import logging
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from typing import Any

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from structlog.tracebacks import ExceptionDictTransformer
from structlog.typing import EventDict, Processor, WrappedLogger

from nerkaanal_api.container import open_container
from nerkaanal_api.errors import install_error_handlers
from nerkaanal_api.health import ReadinessCheck, default_checks
from nerkaanal_api.health import router as health_router
from nerkaanal_api.interviews import router as interviews_router
from nerkaanal_api.request_id import RequestIdMiddleware
from nerkaanal_api.settings import Settings, get_settings
from nerkaanal_core.guardrails import redact_pii
from nerkaanal_core.ports import Clock, LLMProvider


def _redact(value: Any) -> Any:
    if isinstance(value, str):
        return redact_pii(value)
    if isinstance(value, Mapping):
        return {key: _redact(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_redact(item) for item in value]
    return value


def _redact_event(_: WrappedLogger, __: str, event: EventDict) -> EventDict:
    return {key: _redact(value) for key, value in event.items()}


def configure_logging(level: str) -> None:
    """JSON logs with PII redacted, for our own loggers and for libraries (NFR-RAI-05)."""
    shared: list[Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        # No locals in tracebacks: they would hold what the candidate said.
        structlog.processors.ExceptionRenderer(ExceptionDictTransformer(show_locals=False)),
        _redact_event,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
    ]
    structlog.configure(
        processors=[*shared, structlog.processors.JSONRenderer()],
        wrapper_class=structlog.make_filtering_bound_logger(logging.getLevelName(level.upper())),
    )
    handler = logging.StreamHandler()
    handler.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            foreign_pre_chain=[structlog.stdlib.ExtraAdder(), *shared],
            processors=[
                structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                structlog.processors.JSONRenderer(),
            ],
        )
    )
    logging.basicConfig(level=level.upper(), handlers=[handler], force=True)
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        server = logging.getLogger(name)  # uvicorn's own handlers would skip the redaction
        server.handlers.clear()
        server.propagate = True


def create_app(
    settings: Settings | None = None,
    readiness_checks: Mapping[str, ReadinessCheck] | None = None,
    *,
    llm_provider: LLMProvider | None = None,
    clock: Clock | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with open_container(settings, llm_provider, clock) as app.state.container:
            yield

    app = FastAPI(title="Nerkaanal AI API", version="0.0.0", lifespan=lifespan)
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
    if settings.app_env in ("local", "test"):  # no auth yet: not deployable until T2.1
        app.include_router(interviews_router)
    return app
