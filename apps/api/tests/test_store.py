"""Agreed seam: the checkpoint store and call recorder, on real Postgres and Redis."""

from collections.abc import AsyncIterator
from decimal import Decimal
from uuid import UUID

import pytest
import pytest_asyncio
from builders import PLAN, T0
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from nerkaanal_api.db import Interview, LLMCallRow
from nerkaanal_api.interview_repo import create_interview
from nerkaanal_api.settings import Settings
from nerkaanal_api.store import PgCallRecorder, PgInterviewStore, hot_key
from nerkaanal_core.domain import (
    CompetencySignal,
    EndReason,
    InterviewState,
    InterviewStatus,
    LLMCall,
    LLMTask,
    SignalLevel,
    Speaker,
    Stage,
    Turn,
    TurnAnalysis,
)
from nerkaanal_core.ports import StateConflictError


@pytest_asyncio.fixture
async def engine(settings: Settings) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(settings.database_url)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def redis(settings: Settings) -> AsyncIterator[Redis]:
    client = Redis.from_url(settings.redis_url)
    yield client
    await client.aclose()


@pytest.fixture
def sessions(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


@pytest.fixture
def store(sessions: async_sessionmaker[AsyncSession], redis: Redis) -> PgInterviewStore:
    return PgInterviewStore(sessions, redis)


@pytest_asyncio.fixture
async def interview_id(sessions: async_sessionmaker[AsyncSession]) -> UUID:
    async with sessions.begin() as session:
        interview = await create_interview(session, config={}, plan=PLAN, now=T0)
        return interview.id


def new_state(interview_id: UUID) -> InterviewState:
    return InterviewState(
        interview_id=interview_id,
        plan=PLAN,
        stage=Stage.INTRO,
        started_at=T0,
        stage_started_at=T0,
    )


def turn(seq: int, speaker: Speaker = Speaker.CANDIDATE) -> Turn:
    return Turn(
        seq=seq,
        speaker=speaker,
        stage=Stage.INTRO,
        text=f"turn {seq}",
        start_offset_ms=seq * 1000,
        end_offset_ms=seq * 1000,
    )


async def test_a_checkpoint_round_trips(store: PgInterviewStore, interview_id: UUID) -> None:
    assert await store.load(interview_id) is None
    state = new_state(interview_id)
    state.turns.append(turn(1))
    state.coverage["rag"] = SignalLevel.WEAK

    await store.checkpoint(state, state.turns)

    assert await store.load(interview_id) == state


async def test_state_survives_losing_redis(
    store: PgInterviewStore, redis: Redis, interview_id: UUID
) -> None:
    state = new_state(interview_id)
    await store.checkpoint(state, [])
    assert await redis.ttl(hot_key(interview_id)) > 23 * 3600

    await redis.delete(hot_key(interview_id))

    assert await store.load(interview_id) == state


async def test_redis_being_down_does_not_stop_the_interview(
    sessions: async_sessionmaker[AsyncSession],
    interview_id: UUID,
) -> None:
    store = PgInterviewStore(sessions, Redis.from_url("redis://localhost:1/0"))
    state = new_state(interview_id)

    await store.checkpoint(state, [])

    assert await store.load(interview_id) == state


async def test_a_stale_hot_copy_is_ignored(
    store: PgInterviewStore, redis: Redis, interview_id: UUID
) -> None:
    state = new_state(interview_id)
    await store.checkpoint(state, [])
    stale = await redis.get(hot_key(interview_id))
    assert stale is not None
    state.difficulty = 0.9
    await store.checkpoint(state, [])
    await redis.set(hot_key(interview_id), stale)

    loaded = await store.load(interview_id)

    assert loaded is not None
    assert loaded.difficulty == 0.9


async def test_concurrent_checkpoints_conflict_and_write_nothing(
    store: PgInterviewStore, interview_id: UUID
) -> None:
    state = new_state(interview_id)
    await store.checkpoint(state, [])
    other = await store.load(interview_id)
    assert other is not None
    await store.checkpoint(state, [turn(1)])

    with pytest.raises(StateConflictError):
        await store.checkpoint(other, [turn(1)])


async def test_starting_and_ending_update_the_interview_row(
    store: PgInterviewStore,
    sessions: async_sessionmaker[AsyncSession],
    interview_id: UUID,
) -> None:
    state = new_state(interview_id)
    await store.checkpoint(state, [])
    async with sessions() as session:
        live = await session.get_one(Interview, interview_id)
    assert (live.status, live.started_at) == (InterviewStatus.LIVE, T0)

    state.end_reason = EndReason.TIME_UP
    state.turns.append(turn(1))
    await store.checkpoint(state, [turn(1)])
    async with sessions() as session:
        ended = await session.get_one(Interview, interview_id)
    assert (ended.status, ended.end_reason) == (InterviewStatus.COMPLETED, "time_up")
    assert ended.ended_at is not None
    assert (ended.ended_at - T0).total_seconds() == 1


RAG_WEAK = CompetencySignal(competency="rag", level=SignalLevel.WEAK)


async def test_analyses_come_back_in_turn_order(
    store: PgInterviewStore, interview_id: UUID
) -> None:
    state = new_state(interview_id)
    turns = [turn(1), turn(2), turn(3)]
    await store.checkpoint(state, turns)
    await store.save_analysis(interview_id, turns[2].id, TurnAnalysis(signals=["late"]))
    await store.save_analysis(interview_id, turns[1].id, TurnAnalysis(coverage=[RAG_WEAK]))

    found = await store.analyses(interview_id)

    assert [seq for seq, _ in found] == [2, 3]
    assert found[0][1].coverage == [RAG_WEAK]


async def test_metered_costs_add_up_on_the_interview(
    sessions: async_sessionmaker[AsyncSession],
    interview_id: UUID,
) -> None:
    """AC-NFR-COST-03."""
    recorder = PgCallRecorder(sessions)
    for cost in (0.0012345678, 0.02):
        await recorder.record(
            LLMCall(
                interview_id=interview_id,
                task=LLMTask.TURN,
                provider="anthropic",
                model="anthropic/x",
                prompt_name="p",
                prompt_version="1",
                cost_usd=cost,
                latency_ms=5,
                status="ok",
            )
        )

    async with sessions() as session:
        interview = await session.get_one(Interview, interview_id)
        calls = (
            await session.scalars(
                select(LLMCallRow.cost_usd).where(LLMCallRow.interview_id == interview_id)
            )
        ).all()
    assert interview.cost_usd == sum(calls) == Decimal("0.021235")
