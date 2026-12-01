"""Liveness and readiness endpoints.

`/healthz` never touches dependencies (used by the platform to restart a dead process).
`/readyz` checks every dependency (used to route traffic only to ready instances).
"""

import asyncio
from collections.abc import Awaitable, Callable, Mapping

import asyncpg
import structlog
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from redis.asyncio import Redis

from nerkaanal_api.errors import problem_response
from nerkaanal_api.settings import Settings

ReadinessCheck = Callable[[], Awaitable[None]]

CHECK_TIMEOUT_S = 2.0

log = structlog.get_logger()
router = APIRouter(tags=["health"])


def default_checks(settings: Settings) -> dict[str, ReadinessCheck]:
    async def postgres() -> None:
        # asyncpg takes a plain postgres URL, without SQLAlchemy's "+asyncpg" driver suffix
        conn = await asyncpg.connect(settings.database_url.replace("+asyncpg", "", 1))
        try:
            await conn.execute("SELECT 1")
        finally:
            await conn.close()

    async def redis() -> None:
        client = Redis.from_url(settings.redis_url)
        try:
            await client.ping()
        finally:
            await client.aclose()

    return {"postgres": postgres, "redis": redis}


async def _run(name: str, check: ReadinessCheck) -> str:
    try:
        await asyncio.wait_for(check(), timeout=CHECK_TIMEOUT_S)
    except Exception as exc:
        log.warning("readiness_check_failed", check=name, error=repr(exc))
        return "error"
    return "ok"


@router.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/readyz", response_model=None)
async def readyz(request: Request) -> dict[str, object] | JSONResponse:
    checks: Mapping[str, ReadinessCheck] = request.app.state.readiness_checks
    results = await asyncio.gather(*(_run(name, check) for name, check in checks.items()))
    statuses = dict(zip(checks, results, strict=True))
    if all(status == "ok" for status in statuses.values()):
        return {"status": "ok", "checks": statuses}
    return problem_response(
        request,
        503,
        "SERVICE_UNAVAILABLE",
        "A required dependency is unavailable.",
        checks=statuses,
    )
