"""InterviewEngine: the one brain behind the voice and text transports (ARCHITECTURE §5.1)."""

import asyncio
import logging
import re
from collections.abc import AsyncGenerator, AsyncIterator, Sequence
from contextlib import aclosing
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from pydantic import BaseModel

from nerkaanal_core.domain import (
    EndReason,
    GuardrailFlag,
    GuardrailKind,
    InterviewPlan,
    InterviewState,
    LLMMessage,
    LLMTask,
    Speaker,
    Turn,
    TurnAction,
)
from nerkaanal_core.guardrails import contains_banned_topic, delimit_candidate_input
from nerkaanal_core.interview_graph import Decision, plan_turn
from nerkaanal_core.interview_graph.timekeeper import total_minutes_left, total_time_up
from nerkaanal_core.ports import (
    LLM,
    AllModelsFailedError,
    Clock,
    InterviewStore,
    StateConflictError,
)
from nerkaanal_core.prompts import PromptRegistry
from nerkaanal_core.turn_analyzer import analyze_turn, apply_analysis

log = logging.getLogger(__name__)

HISTORY_TURNS = 12  # older turns are left out of the prompt to protect the latency budget
REPLY_LEASE = timedelta(seconds=60)  # after a crash, the candidate can speak again this soon
END_ATTEMPTS = 3

_SENTENCE = re.compile(r".*?[.!?][\"')\]]*\s+|.*?\n", re.DOTALL)
_NOT_AN_ANSWER = {TurnAction.CLARIFY, TurnAction.REDIRECT, TurnAction.CLOSE}


class InterviewNotLiveError(Exception):
    """The interview hasn't started or has already ended."""


class ReplyInProgressError(Exception):
    """The interviewer is still answering the previous message."""


class TurnAccepted(BaseModel):
    turn: Turn


class TokenDelta(BaseModel):
    text: str


class TurnCompleted(BaseModel):
    turn: Turn


EngineEvent = TurnAccepted | TokenDelta | TurnCompleted


class InterviewEngine:
    def __init__(
        self,
        llm: LLM,
        store: InterviewStore,
        clock: Clock,
        prompts: PromptRegistry | None = None,
    ) -> None:
        self._llm = llm
        self._store = store
        self._clock = clock
        self._prompts = prompts or PromptRegistry()
        self._analyses: set[asyncio.Task[None]] = set()

    async def start(self, interview_id: UUID, plan: InterviewPlan) -> Turn:
        now = self._clock.now()
        state = InterviewState(
            interview_id=interview_id,
            plan=plan,
            stage=plan.stages[0].stage,
            started_at=now,
            stage_started_at=now,
        )
        text = self._prompts.render(
            "opening", role_title=plan.role_title, minutes=round(plan.total_minutes)
        ).text
        turn = self._add_turn(state, Speaker.INTERVIEWER, text, now, TurnAction.ASK_NEW_QUESTION)
        await self._store.checkpoint(state, [turn])
        return turn

    async def respond(self, interview_id: UUID, text: str) -> AsyncGenerator[EngineEvent, None]:
        """Persist the candidate's turn, then return the stream of reply events.

        Errors raised here (before streaming) mean the turn was not accepted.
        """
        state = await self._live_state(interview_id)
        now = self._clock.now()
        if state.reply_pending_until and now < state.reply_pending_until:
            raise ReplyInProgressError
        for seq, analysis in await self._store.analyses(interview_id):
            if seq not in state.analyzed_seqs:
                apply_analysis(state, seq, analysis)

        last = state.turns[-1]
        is_retry = last.speaker is Speaker.CANDIDATE and last.text == text
        turn = last if is_retry else self._add_turn(state, Speaker.CANDIDATE, text, now)
        state.reply_pending_until = now + REPLY_LEASE
        await self._store.checkpoint(state, [] if is_retry else [turn])
        return self._reply(state, turn, now)

    async def end(self, interview_id: UUID) -> Turn:
        """End on request. Safe to call again: returns the same closing turn."""
        for _ in range(END_ATTEMPTS):
            state = await self._store.load(interview_id)
            if state is None:
                raise InterviewNotLiveError
            if state.end_reason:
                return state.turns[-1]
            now = self._clock.now()
            time_up = total_time_up(state, now)
            state.end_reason = EndReason.TIME_UP if time_up else EndReason.USER_ENDED
            state.reply_pending_until = None
            text = self._prompts.render("closing", early=not time_up).text
            turn = self._add_turn(state, Speaker.INTERVIEWER, text, now, TurnAction.CLOSE)
            try:
                await self._store.checkpoint(state, [turn])
            except StateConflictError:
                continue  # a reply finished in the meantime: end after it
            return turn
        raise StateConflictError

    async def wait_for_analysis(self) -> None:
        """Let background turn analysis finish (shutdown and tests)."""
        await asyncio.gather(*self._analyses, return_exceptions=True)

    async def _live_state(self, interview_id: UUID) -> InterviewState:
        state = await self._store.load(interview_id)
        if state is None or state.end_reason:
            raise InterviewNotLiveError
        return state

    async def _reply(
        self, state: InterviewState, answer: Turn, now: datetime
    ) -> AsyncGenerator[EngineEvent, None]:
        before = state.model_copy(deep=True)
        said = ""
        finished = False
        decision: Decision | None = None
        failure: AllModelsFailedError | None = None
        turn: Turn | None = None
        try:
            yield TurnAccepted(turn=answer)
            competencies = state.stage_plan.competencies
            question = self._last_interviewer_text(state)
            decision = plan_turn(state, answer.text, now)
            if competencies and decision.action not in _NOT_AN_ANSWER:
                self._analyze_in_background(state.interview_id, competencies, question, answer)
            async for sentence in self._speech(state, decision, question, now):
                said += sentence
                yield TokenDelta(text=sentence)
            finished = True
        except AllModelsFailedError as exc:
            failure = exc
        finally:
            # Runs on success, failure and disconnect. Shielded, so a cancelled request still saves.
            save = asyncio.ensure_future(self._save_reply(state, before, decision, said, finished))
            turn = await asyncio.shield(save)
        if turn is not None:
            yield TurnCompleted(turn=turn)
        elif failure is not None:
            raise failure

    async def _save_reply(
        self,
        state: InterviewState,
        before: InterviewState,
        decision: Decision | None,
        said: str,
        finished: bool,
    ) -> Turn | None:
        turn: Turn | None = None
        if decision is None or not said:
            state = before  # nothing was said, so the decision never happened
        else:
            turn = self._add_turn(
                state,
                Speaker.INTERVIEWER,
                said,
                self._clock.now(),
                decision.action,
                question_id=decision.question.id if decision.question else None,
                interrupted=not finished,
            )
        state.reply_pending_until = None
        try:
            await self._store.checkpoint(state, [turn] if turn else [])
        except StateConflictError:
            log.warning("reply_discarded_interview_changed interview_id=%s", state.interview_id)
            return None
        return turn

    async def _speech(
        self, state: InterviewState, decision: Decision, last_question: str, now: datetime
    ) -> AsyncIterator[str]:
        """The reply, sentence by sentence, with banned questions removed."""
        if decision.action is TurnAction.CLOSE:
            yield self._prompts.render("closing", early=False).text
            return
        dropped = False
        kept = ""
        async for sentence in self._sentences(state, decision, last_question, now):
            if contains_banned_topic(sentence):
                state.flags.append(
                    GuardrailFlag(kind=GuardrailKind.BANNED_TOPIC, seq=state.next_seq)
                )
                dropped = True
                continue
            kept += sentence
            yield sentence
        if not kept or (dropped and "?" not in kept):  # the candidate needs something to answer
            question = decision.question.text if decision.question else ""
            yield self._prompts.render("safe_reply", question=question).text

    async def _sentences(
        self, state: InterviewState, decision: Decision, last_question: str, now: datetime
    ) -> AsyncIterator[str]:
        directive = self._prompts.render(
            "interviewer_directive",
            action=decision.action.value,
            stage=decision.stage.value,
            minutes_left=max(0, round(total_minutes_left(state.plan, state.started_at, now))),
            question=decision.question.text if decision.question else "",
            last_question=last_question,
            probe=decision.probe.text if decision.probe else "",
            difficulty=round(state.difficulty, 1),
            competency=decision.competency or "",
            hint_level=decision.hint_level,
            code_summary=state.code_context.summary if state.code_context else "",
        )
        stream = self._llm.stream(
            LLMTask.TURN,
            [
                self._system_message(state.plan),
                LLMMessage(role="system", content=directive.text),
                *_history(state.turns),
            ],
            interview_id=state.interview_id,
            prompt_ref=directive.ref,
        )
        buffer = ""
        async with aclosing(stream) as tokens:
            async for token in tokens:
                buffer += token
                while match := _SENTENCE.match(buffer):
                    yield match.group()
                    buffer = buffer[match.end() :]
        if buffer:
            yield buffer

    def _system_message(self, plan: InterviewPlan) -> LLMMessage:
        text = self._prompts.render(
            "interviewer_system",
            role_title=plan.role_title,
            stages=[
                {
                    "stage": s.stage.value,
                    "minutes": f"{s.minutes:g}",
                    "competencies": s.competencies,
                }
                for s in plan.stages
            ],
        ).text
        return LLMMessage(role="system", content=text, cacheable=True)

    def _analyze_in_background(
        self, interview_id: UUID, competencies: Sequence[str], question: str, answer: Turn
    ) -> None:
        async def run() -> None:
            try:
                analysis = await analyze_turn(
                    self._llm, self._prompts, interview_id, competencies, question, answer
                )
                await self._store.save_analysis(interview_id, answer.id, analysis)
            except Exception:
                log.exception("turn_analysis_failed interview_id=%s", interview_id)

        task = asyncio.create_task(run())
        self._analyses.add(task)
        task.add_done_callback(self._analyses.discard)

    @staticmethod
    def _last_interviewer_text(state: InterviewState) -> str:
        turns = (t.text for t in reversed(state.turns) if t.speaker is Speaker.INTERVIEWER)
        return next(turns, "")

    @staticmethod
    def _add_turn(
        state: InterviewState,
        speaker: Speaker,
        text: str,
        now: datetime,
        action: TurnAction | None = None,
        **fields: Any,
    ) -> Turn:
        offset_ms = round((now - state.started_at).total_seconds() * 1000)
        turn = Turn(
            seq=state.next_seq,
            speaker=speaker,
            stage=state.stage,
            text=text,
            action=action,
            start_offset_ms=offset_ms,
            end_offset_ms=offset_ms,
            **fields,
        )
        state.turns.append(turn)
        return turn


def _history(turns: Sequence[Turn]) -> list[LLMMessage]:
    messages = [LLMMessage(role="user", content="(The interview has begun.)")]
    for turn in turns[-HISTORY_TURNS:]:
        if turn.speaker is Speaker.CANDIDATE:
            content = delimit_candidate_input(turn.text)
            messages.append(LLMMessage(role="user", content=content))
        else:
            messages.append(LLMMessage(role="assistant", content=turn.text))
    return messages
