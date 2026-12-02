"""Interview endpoints (docs/API_DOCUMENTATION.md §3). Text mode only until Phase 4."""

import json
from collections.abc import AsyncGenerator
from datetime import datetime
from typing import Annotated, Any, Literal, cast
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import select
from sse_starlette import EventSourceResponse, ServerSentEvent

from nerkaanal_api.container import Container
from nerkaanal_api.db import Interview, TurnRow
from nerkaanal_api.errors import ApiError, problem_body
from nerkaanal_api.fixed_plan import fixed_plan
from nerkaanal_api.interview_repo import create_interview, find_interview
from nerkaanal_core.domain import (
    InterviewMode,
    InterviewPlan,
    InterviewStatus,
    Seniority,
    Speaker,
    Stage,
)
from nerkaanal_core.engine import (
    EngineEvent,
    InterviewNotLiveError,
    ReplyInProgressError,
    TokenDelta,
    TurnAccepted,
)
from nerkaanal_core.interview_graph.timekeeper import total_minutes_left
from nerkaanal_core.ports import AllModelsFailedError, ProviderError, StateConflictError

POLICY_VERSION = "2026-12"
MAX_MESSAGE_CHARS = 4000

log = structlog.get_logger()
router = APIRouter(prefix="/v1/interviews", tags=["interviews"])


class InterviewConfig(BaseModel):
    """Values are limited to what Phase 1 can actually run; later phases widen them."""

    model_config = ConfigDict(extra="forbid")

    role_family: Literal["ai_engineer"]
    seniority: Seniority
    type: Literal["mixed"]
    duration_min: Literal[5, 15, 30, 45]
    persona: Literal["mentor", "bar_raiser", "startup_cto"] = "mentor"
    language: Literal["en"] = "en"
    voice_enabled: Literal[False] = False


class CreateInterviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: Literal["practice"]
    config: InterviewConfig


class ConsentRequest(BaseModel):
    recording: bool
    evaluation: Literal[True]


class MessageRequest(BaseModel):
    text: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_MESSAGE_CHARS)
    ]


class PlanStageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    stage: Stage
    minutes: float
    competencies: list[str]


class PlanOut(BaseModel):
    """The plan without its seed questions, which the candidate must not see in advance."""

    model_config = ConfigDict(from_attributes=True)

    plan_version: int
    total_minutes: float
    stages: list[PlanStageOut]


class InterviewOut(BaseModel):
    id: UUID
    mode: InterviewMode
    preset: str | None
    status: InterviewStatus
    current_stage: Stage | None
    config: InterviewConfig
    plan: PlanOut | None
    started_at: datetime | None
    ended_at: datetime | None
    end_reason: str | None
    created_at: datetime
    time_left_s: float | None  # while live; negative once the time is up


class Features(BaseModel):
    brain_panel: bool = False
    latency_hud: bool = False


class StartOut(BaseModel):
    livekit: None = None
    interview: InterviewOut
    features: Features = Features()


class TurnOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    seq: int
    speaker: Speaker
    stage: Stage
    text: str
    start_offset_ms: int
    end_offset_ms: int
    interrupted: bool


class TranscriptOut(BaseModel):
    items: list[TurnOut]
    next_cursor: None = None


def get_container(request: Request) -> Container:
    return cast(Container, request.app.state.container)


ContainerDep = Annotated[Container, Depends(get_container)]


async def get_interview(interview_id: UUID, container: ContainerDep) -> Interview:
    async with container.sessions() as session:
        interview = await find_interview(session, interview_id)
    if interview is None:
        raise ApiError(404, "NOT_FOUND", "Interview not found.")
    return interview


InterviewDep = Annotated[Interview, Depends(get_interview)]


def _out(row: Interview, now: datetime) -> InterviewOut:
    plan = InterviewPlan.model_validate(row.plan) if row.plan else None
    time_left_s = None
    if plan and row.started_at and row.status == InterviewStatus.LIVE:
        time_left_s = total_minutes_left(plan, row.started_at, now) * 60
    return InterviewOut.model_validate(
        {
            **{
                f: getattr(row, f)
                for f in InterviewOut.model_fields
                if f not in ("plan", "time_left_s")
            },
            "plan": plan,
            "time_left_s": time_left_s,
        }
    )


def _require(interview: Interview, *allowed: InterviewStatus) -> None:
    if interview.status not in allowed:
        detail = f"Not allowed while the interview is {interview.status}."
        raise ApiError(409, "INVALID_STATE", detail)


@router.post("", status_code=201)
async def create(body: CreateInterviewRequest, container: ContainerDep) -> InterviewOut:
    async with container.sessions.begin() as session:
        interview = await create_interview(
            session,
            config=body.config.model_dump(),
            plan=fixed_plan(body.config.duration_min),
            now=container.clock.now(),
        )
    return _out(interview, container.clock.now())


@router.get("/{interview_id}")
async def read(interview: InterviewDep, container: ContainerDep) -> InterviewOut:
    return _out(interview, container.clock.now())


@router.post("/{interview_id}/consent")
async def consent(
    body: ConsentRequest, interview: InterviewDep, container: ContainerDep
) -> InterviewOut:
    _require(interview, InterviewStatus.READY)
    async with container.sessions.begin() as session:
        row = await session.get_one(Interview, interview.id)
        row.consent = {
            **body.model_dump(),
            "accepted_at": container.clock.now().isoformat(),
            "policy_version": POLICY_VERSION,
        }
    return _out(row, container.clock.now())


@router.post("/{interview_id}/start")
async def start(interview: InterviewDep, container: ContainerDep) -> StartOut:
    _require(interview, InterviewStatus.READY)
    if not interview.consent:
        raise ApiError(412, "CONSENT_REQUIRED", "Accept the consent screen first.")
    try:
        await container.engine.start(interview.id, InterviewPlan.model_validate(interview.plan))
    except StateConflictError:
        raise ApiError(409, "INVALID_STATE", "The interview has already started.") from None
    return StartOut(
        interview=_out(await get_interview(interview.id, container), container.clock.now())
    )


@router.post(
    "/{interview_id}/messages",
    response_class=EventSourceResponse,
    responses={200: {"content": {"text/event-stream": {"schema": {"type": "string"}}}}},
)
async def message(
    body: MessageRequest, request: Request, interview: InterviewDep, container: ContainerDep
) -> EventSourceResponse:
    _require(interview, InterviewStatus.LIVE)
    try:
        events = await container.engine.respond(interview.id, body.text)
    except InterviewNotLiveError:
        raise ApiError(409, "INVALID_STATE", "The interview is not live.") from None
    except (ReplyInProgressError, StateConflictError):
        detail = "The interviewer is still replying to your last message."
        raise ApiError(409, "INVALID_STATE", detail) from None
    return EventSourceResponse(_sse(request, events))


@router.post("/{interview_id}/end")
async def end(interview: InterviewDep, container: ContainerDep) -> InterviewOut:
    _require(interview, InterviewStatus.LIVE, InterviewStatus.COMPLETED)
    await container.engine.end(interview.id)
    return _out(await get_interview(interview.id, container), container.clock.now())


@router.get("/{interview_id}/transcript")
async def transcript(interview: InterviewDep, container: ContainerDep) -> TranscriptOut:
    async with container.sessions() as session:
        rows = await session.scalars(
            select(TurnRow).where(TurnRow.interview_id == interview.id).order_by(TurnRow.seq)
        )
        return TranscriptOut(items=[TurnOut.model_validate(row) for row in rows])


async def _sse(
    request: Request, events: AsyncGenerator[EngineEvent, None]
) -> AsyncGenerator[ServerSentEvent, None]:
    try:
        async for event in events:
            yield _event(event)
        yield _sse_event("done", {})
    except (AllModelsFailedError, ProviderError) as exc:
        log.warning("reply_failed", error=repr(exc))
        detail = "The interviewer could not reply. Please try again."
        yield _sse_event("error", problem_body(request, 502, "UPSTREAM_ERROR", detail))
    except Exception:
        log.exception("reply_crashed")
        detail = "An unexpected error occurred."
        yield _sse_event("error", problem_body(request, 500, "INTERNAL_ERROR", detail))
    finally:
        await events.aclose()  # on disconnect, lets the engine save what was said


def _event(event: EngineEvent) -> ServerSentEvent:
    if isinstance(event, TokenDelta):
        return _sse_event("token", {"delta": event.text})
    turn = event.turn
    if isinstance(event, TurnAccepted):
        return _sse_event("turn.accepted", {"turn_id": str(turn.id), "seq": turn.seq})
    return _sse_event(
        "turn.completed",
        {
            "turn_id": str(turn.id),
            "seq": turn.seq,
            "action": turn.action,
            "stage": turn.stage,
            "interrupted": turn.interrupted,
        },
    )


def _sse_event(name: str, data: dict[str, Any]) -> ServerSentEvent:
    return ServerSentEvent(event=name, data=json.dumps(data))
