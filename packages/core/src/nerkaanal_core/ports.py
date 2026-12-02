"""Interfaces the core depends on. Apps and tests inject the adapters."""

from collections.abc import AsyncGenerator, Mapping, Sequence
from datetime import datetime
from typing import Any, Protocol
from uuid import UUID

from pydantic import BaseModel

from nerkaanal_core.domain import (
    InterviewState,
    LLMCall,
    LLMMessage,
    LLMTask,
    PromptRef,
    Turn,
    TurnAnalysis,
)


class AllModelsFailedError(Exception):
    """No model in the task's chain produced a usable answer."""


class LLM(Protocol):
    """Task-routed LLM access. Implemented by `LLMGateway`."""

    def stream(
        self,
        task: LLMTask,
        messages: Sequence[LLMMessage],
        *,
        interview_id: UUID | None,
        prompt_ref: PromptRef,
    ) -> AsyncGenerator[str, None]: ...

    async def structured[T: BaseModel](
        self,
        task: LLMTask,
        messages: Sequence[LLMMessage],
        schema: type[T],
        *,
        interview_id: UUID | None,
        prompt_ref: PromptRef,
    ) -> T: ...


class Usage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0
    cost_usd: float = 0


class ProviderError(Exception):
    """A provider call failed. `retryable` failures move on to the next model in the chain."""

    def __init__(self, code: str, *, retryable: bool = True) -> None:
        super().__init__(code)
        self.code = code
        self.retryable = retryable


class LLMProvider(Protocol):
    """Raw model access, one model at a time. Stream yields text, then one final `Usage`."""

    def stream(
        self, model: str, messages: Sequence[LLMMessage]
    ) -> AsyncGenerator[str | Usage, None]: ...

    async def complete(
        self, model: str, messages: Sequence[LLMMessage], schema: type[BaseModel]
    ) -> tuple[str, Usage]: ...


class CallRecorder(Protocol):
    async def record(self, call: LLMCall) -> None: ...


class Tracer(Protocol):
    def trace(self, call: LLMCall, messages: Sequence[LLMMessage], output: str) -> str | None:
        """Send a (redacted) call to the tracing backend; returns its trace ID."""
        ...


class StateConflictError(Exception):
    """The checkpoint changed since it was loaded."""


class InterviewStore(Protocol):
    async def load(self, interview_id: UUID) -> InterviewState | None: ...

    async def checkpoint(self, state: InterviewState, new_turns: Sequence[Turn]) -> None:
        """Persist the new turns and the state together, then bump `state.version`.

        Raises StateConflictError if the stored version is not `state.version`.
        """
        ...

    async def save_analysis(
        self, interview_id: UUID, turn_id: UUID, analysis: TurnAnalysis
    ) -> None: ...

    async def analyses(self, interview_id: UUID) -> Sequence[tuple[int, TurnAnalysis]]:
        """Every stored analysis, as (turn seq, analysis), oldest turn first."""
        ...


class Clock(Protocol):
    def now(self) -> datetime: ...


class Embeddings(Protocol):
    async def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


class EventBus(Protocol):
    async def publish(self, interview_id: UUID, event: str, payload: Mapping[str, Any]) -> None: ...


class CodeRunner(Protocol):
    async def run(
        self, language: str, code: str, tests: Sequence[Mapping[str, Any]]
    ) -> Mapping[str, Any]: ...
