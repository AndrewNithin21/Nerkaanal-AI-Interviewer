"""Deterministic stand-ins for external services: used by tests and MOCK_PROVIDERS=true."""

import asyncio
import re
from collections.abc import AsyncGenerator, Iterable, Sequence
from datetime import datetime, timedelta
from uuid import UUID

from pydantic import BaseModel

from nerkaanal_core.domain import InterviewState, LLMMessage, Turn, TurnAnalysis
from nerkaanal_core.ports import ProviderError, StateConflictError, Usage

_QUESTION = re.compile(r"<question>(.*?)</question>", re.DOTALL)


class FakeLLM:
    """An `LLMProvider` that never touches the network.

    Scripted `replies` / `structured` outputs are used in order. After that it answers with
    `default_reply`, or (for a realistic offline demo) with the question it was told to ask.
    """

    def __init__(
        self,
        replies: Iterable[str] = (),
        structured: Iterable[str] = (),
        *,
        default_reply: str | None = None,
        failing: Iterable[str] = (),
        slow: Iterable[str] = (),
        breaks_midway: Iterable[str] = (),
        error: ProviderError | None = None,
    ) -> None:
        self.replies = list(replies)
        self.structured = list(structured)
        self.default_reply = default_reply
        self.failing = set(failing)
        self.slow = set(slow)
        self.breaks_midway = set(breaks_midway)
        self.error = error or ProviderError("server_error")
        self.requests: list[Sequence[LLMMessage]] = []

    async def stream(
        self, model: str, messages: Sequence[LLMMessage]
    ) -> AsyncGenerator[str | Usage, None]:
        await self._begin(model, messages)
        text = self.replies.pop(0) if self.replies else self._improvise(messages)
        for i, word in enumerate(re.findall(r"\S+\s*", text)):
            if i == 1 and model in self.breaks_midway:
                raise self.error
            await asyncio.sleep(0)
            yield word
        yield self._usage(text)

    async def complete(
        self, model: str, messages: Sequence[LLMMessage], schema: type[BaseModel]
    ) -> tuple[str, Usage]:
        await self._begin(model, messages)
        text = self.structured.pop(0) if self.structured else "{}"
        return text, self._usage(text)

    async def _begin(self, model: str, messages: Sequence[LLMMessage]) -> None:
        self.requests.append(messages)
        if model in self.slow:
            await asyncio.sleep(60)
        if model in self.failing:
            raise self.error

    def _improvise(self, messages: Sequence[LLMMessage]) -> str:
        if self.default_reply is not None:
            return self.default_reply
        for message in reversed(messages):
            if match := _QUESTION.search(message.content):
                return f"Thanks, that helps. {match.group(1)}"
        return "Thanks. Could you walk me through a concrete example of that?"

    @staticmethod
    def _usage(text: str) -> Usage:
        tokens = len(text.split())
        return Usage(input_tokens=10, output_tokens=tokens, cost_usd=0.000001 * tokens)


class FakeClock:
    def __init__(self, now: datetime) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now

    def advance(self, minutes: float) -> None:
        self._now += timedelta(minutes=minutes)


class InMemoryStore:
    """An `InterviewStore` that keeps serialized copies, like a real database would."""

    def __init__(self) -> None:
        self.states: dict[UUID, str] = {}
        self.turns: dict[UUID, list[Turn]] = {}
        self.saved_analyses: dict[UUID, dict[UUID, TurnAnalysis]] = {}

    async def load(self, interview_id: UUID) -> InterviewState | None:
        saved = self.states.get(interview_id)
        return InterviewState.model_validate_json(saved) if saved else None

    async def checkpoint(self, state: InterviewState, new_turns: Sequence[Turn]) -> None:
        stored = await self.load(state.interview_id)
        if (stored.version if stored else 0) != state.version:
            raise StateConflictError
        state.version += 1
        self.states[state.interview_id] = state.model_dump_json()
        self.turns.setdefault(state.interview_id, []).extend(new_turns)

    async def save_analysis(
        self, interview_id: UUID, turn_id: UUID, analysis: TurnAnalysis
    ) -> None:
        self.saved_analyses.setdefault(interview_id, {})[turn_id] = analysis

    async def analyses(self, interview_id: UUID) -> Sequence[tuple[int, TurnAnalysis]]:
        found = self.saved_analyses.get(interview_id, {})
        turns = self.turns.get(interview_id, [])
        return [(t.seq, found[t.id]) for t in turns if t.id in found]
