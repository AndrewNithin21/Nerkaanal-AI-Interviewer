"""Builds the core's dependencies from settings."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from nerkaanal_api.settings import Settings
from nerkaanal_api.store import PgCallRecorder, PgInterviewStore
from nerkaanal_core.domain import LLMTask
from nerkaanal_core.engine import InterviewEngine
from nerkaanal_core.fakes import FakeLLM
from nerkaanal_core.llm_gateway import LLMGateway
from nerkaanal_core.ports import Clock, LLMProvider, Tracer

MOCK_MODEL = "mock/interviewer"


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


@dataclass
class Container:
    sessions: async_sessionmaker[AsyncSession]
    engine: InterviewEngine
    clock: Clock


@asynccontextmanager
async def open_container(
    settings: Settings, llm_provider: LLMProvider | None, clock: Clock | None
) -> AsyncIterator[Container]:
    database = create_async_engine(
        settings.database_url,
        pool_pre_ping=True,
        hide_parameters=True,  # keeps answers out of SQL error messages
    )
    redis = Redis.from_url(settings.redis_url)
    sessions = async_sessionmaker(database, expire_on_commit=False)
    clock = clock or SystemClock()
    gateway = LLMGateway(
        llm_provider or _provider(settings),
        _routes(settings),
        PgCallRecorder(sessions),
        tracer=_tracer(settings),
        ttft_timeout_s=settings.llm_turn_ttft_timeout_ms / 1000,
    )
    engine = InterviewEngine(gateway, PgInterviewStore(sessions, redis), clock)
    try:
        yield Container(sessions, engine, clock)
    finally:
        await engine.wait_for_analysis()
        await redis.aclose()
        await database.dispose()


def _routes(settings: Settings) -> dict[LLMTask, list[str]]:
    if settings.mock_providers:
        return {LLMTask.TURN: [MOCK_MODEL], LLMTask.ANALYZE: [MOCK_MODEL]}
    chains = {
        LLMTask.TURN: settings.llm_model_turn,
        LLMTask.ANALYZE: settings.llm_model_analyze,
    }
    return {
        task: [model.strip() for model in chain.split(",") if model.strip()]
        for task, chain in chains.items()
    }


def _provider(settings: Settings) -> LLMProvider:
    if settings.mock_providers:
        return FakeLLM()
    # Imported here because LiteLLM takes seconds to load and mock mode doesn't need it.
    from nerkaanal_core.llm_gateway.litellm_provider import LiteLLMProvider

    keys = {
        "anthropic": settings.anthropic_api_key,
        "openai": settings.openai_api_key,
        "gemini": settings.gemini_api_key,
    }
    return LiteLLMProvider({name: key.get_secret_value() for name, key in keys.items()})


def _tracer(settings: Settings) -> Tracer | None:
    secret = settings.langfuse_secret_key.get_secret_value()
    if settings.mock_providers or not (settings.langfuse_public_key and secret):
        return None
    from langfuse import Langfuse

    from nerkaanal_core.llm_gateway.langfuse_tracer import LangfuseTracer

    client = Langfuse(
        public_key=settings.langfuse_public_key,
        secret_key=secret,
        host=settings.langfuse_host,
    )
    return LangfuseTracer(client)
