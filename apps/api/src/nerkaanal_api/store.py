"""Postgres + Redis adapters for the core's `InterviewStore` and `CallRecorder` ports."""

from collections.abc import Sequence
from datetime import timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

import structlog
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from nerkaanal_api.db import Interview, LLMCallRow, TurnRow
from nerkaanal_core.domain import InterviewState, InterviewStatus, LLMCall, Turn, TurnAnalysis
from nerkaanal_core.ports import StateConflictError

HOT_TTL_S = 24 * 3600
_stored_version = Interview.state_snapshot["version"].as_integer()

log = structlog.get_logger()


def hot_key(interview_id: UUID) -> str:
    return f"interview:{interview_id}:state"


class PgInterviewStore:
    """Durable state in Postgres, hot copy in Redis. Redis is an optimization, never required."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession], redis: Redis) -> None:
        self._sessions = sessions
        self._redis = redis

    async def load(self, interview_id: UUID) -> InterviewState | None:
        async with self._sessions() as session:
            version = await session.scalar(
                select(_stored_version).where(Interview.id == interview_id)
            )
            if version is None:
                return None
            hot = await self._load_hot(interview_id)
            if hot is not None and hot.version == version:
                return hot
            snapshot = await session.scalar(
                select(Interview.state_snapshot).where(Interview.id == interview_id)
            )
        return InterviewState.model_validate(snapshot)

    async def checkpoint(self, state: InterviewState, new_turns: Sequence[Turn]) -> None:
        saved = state.model_copy(update={"version": state.version + 1})
        values: dict[str, Any] = {
            "state_snapshot": saved.model_dump(mode="json"),
            "current_stage": state.stage,
        }
        if state.version == 0:
            values |= {"status": InterviewStatus.LIVE, "started_at": state.started_at}
        if state.end_reason:
            last_offset = timedelta(milliseconds=state.turns[-1].end_offset_ms)
            values |= {
                "status": InterviewStatus.COMPLETED,
                "end_reason": state.end_reason.value,
                "ended_at": state.started_at + last_offset,
            }
        unchanged = (
            _stored_version == state.version
            if state.version
            else Interview.state_snapshot.is_(None)
        )
        async with self._sessions.begin() as session:
            updated = await session.scalar(
                update(Interview)
                .where(Interview.id == state.interview_id, unchanged)
                .values(**values)
                .returning(Interview.id)
            )
            if updated is None:
                raise StateConflictError
            session.add_all(
                TurnRow(interview_id=state.interview_id, **t.model_dump()) for t in new_turns
            )
        state.version = saved.version
        await self._save_hot(state)

    async def save_analysis(
        self, interview_id: UUID, turn_id: UUID, analysis: TurnAnalysis
    ) -> None:
        async with self._sessions.begin() as session:
            await session.execute(
                update(TurnRow)
                .where(TurnRow.id == turn_id, TurnRow.interview_id == interview_id)
                .values(
                    analysis=analysis.model_dump(mode="json"),
                    competency_tags=sorted({s.competency for s in analysis.coverage}),
                )
            )

    async def analyses(self, interview_id: UUID) -> Sequence[tuple[int, TurnAnalysis]]:
        async with self._sessions() as session:
            rows = await session.execute(
                select(TurnRow.seq, TurnRow.analysis)
                .where(
                    TurnRow.interview_id == interview_id,
                    TurnRow.analysis.is_not(None),
                )
                .order_by(TurnRow.seq)
            )
            return [(row.seq, TurnAnalysis.model_validate(row.analysis)) for row in rows]

    async def _load_hot(self, interview_id: UUID) -> InterviewState | None:
        try:
            raw = await self._redis.get(hot_key(interview_id))
        except RedisError as exc:
            log.warning("hot_state_unavailable", error=repr(exc))
            return None
        return InterviewState.model_validate_json(raw) if raw else None

    async def _save_hot(self, state: InterviewState) -> None:
        try:
            key = hot_key(state.interview_id)
            await self._redis.set(key, state.model_dump_json(), ex=HOT_TTL_S)
        except RedisError as exc:  # the copy is now stale, which `load` detects by version
            log.warning("hot_state_not_saved", error=repr(exc))


class PgCallRecorder:
    """Meters LLM calls and keeps the interview's running total in step (NFR-COST-03)."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def record(self, call: LLMCall) -> None:
        # Round once, so the stored calls add up to the stored total exactly.
        cost = round(Decimal(str(call.cost_usd)), 6)
        async with self._sessions.begin() as session:
            session.add(LLMCallRow(**call.model_dump(exclude={"cost_usd"}), cost_usd=cost))
            if call.interview_id:
                await session.execute(
                    update(Interview)
                    .where(Interview.id == call.interview_id)
                    .values(cost_usd=Interview.cost_usd + cost)
                )
