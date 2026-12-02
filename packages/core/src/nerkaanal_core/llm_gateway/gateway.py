import asyncio
import logging
import time
from collections.abc import AsyncGenerator, Callable, Iterator, Mapping, Sequence
from contextlib import aclosing
from uuid import UUID

from pydantic import BaseModel, ValidationError

from nerkaanal_core.domain import LLMCall, LLMMessage, LLMTask, PromptRef
from nerkaanal_core.guardrails import redact_pii
from nerkaanal_core.ports import (
    AllModelsFailedError,
    CallRecorder,
    LLMProvider,
    ProviderError,
    Tracer,
    Usage,
)

log = logging.getLogger(__name__)

FAILURE_THRESHOLD = 3
OPEN_SECONDS = 30.0
STRUCTURED_ATTEMPTS_PER_MODEL = 2


class _Breaker:
    """Closed → open after repeated failures → half-open (one trial) after OPEN_SECONDS."""

    def __init__(self, monotonic: Callable[[], float]) -> None:
        self._monotonic = monotonic
        self._failures = 0
        self._retry_at: float | None = None

    def allows(self) -> bool:
        if self._retry_at is None:
            return True
        if self._monotonic() < self._retry_at:
            return False
        self._retry_at = self._monotonic() + OPEN_SECONDS  # let this one trial through
        return True

    def succeeded(self) -> None:
        self._failures = 0
        self._retry_at = None

    def failed(self) -> None:
        self._failures += 1
        if self._failures >= FAILURE_THRESHOLD:
            self._retry_at = self._monotonic() + OPEN_SECONDS


class _Attempt:
    """Measures and reports one provider call."""

    def __init__(
        self,
        gateway: "LLMGateway",
        model: str,
        status: str,
        *,
        task: LLMTask,
        interview_id: UUID | None,
        prompt_ref: PromptRef,
    ) -> None:
        self._gateway = gateway
        self._model = model
        self._ok_status = status
        self._task = task
        self._interview_id = interview_id
        self._prompt_ref = prompt_ref
        self._started = gateway.monotonic()
        self.ttft_ms: int | None = None
        self.usage = Usage()
        self.output = ""

    def elapsed_ms(self) -> int:
        return round((self._gateway.monotonic() - self._started) * 1000)

    async def finish(self, messages: Sequence[LLMMessage], error: str | None = None) -> None:
        call = LLMCall(
            interview_id=self._interview_id,
            task=self._task,
            provider=provider_of(self._model),
            model=self._model,
            prompt_name=self._prompt_ref.name,
            prompt_version=str(self._prompt_ref.version),
            latency_ms=self.elapsed_ms(),
            ttft_ms=self.ttft_ms,
            status="error" if error else self._ok_status,
            error_code=error,
            **self.usage.model_dump(),
        )
        await self._gateway.report(call, messages, self.output)


def provider_of(model: str) -> str:
    return model.split("/", 1)[0]


class LLMGateway:
    """Implements the `LLM` port on top of an `LLMProvider`."""

    def __init__(
        self,
        provider: LLMProvider,
        routes: Mapping[LLMTask, Sequence[str]],
        recorder: CallRecorder,
        *,
        tracer: Tracer | None = None,
        ttft_timeout_s: float = 3.0,
        timeout_s: float = 30.0,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._provider = provider
        self._routes = routes
        self._recorder = recorder
        self._tracer = tracer
        self._ttft_timeout_s = ttft_timeout_s
        self._timeout_s = timeout_s
        self.monotonic = monotonic
        self._breakers: dict[str, _Breaker] = {}

    async def stream(
        self,
        task: LLMTask,
        messages: Sequence[LLMMessage],
        *,
        interview_id: UUID | None,
        prompt_ref: PromptRef,
    ) -> AsyncGenerator[str, None]:
        for model, status in self._candidates(task):
            attempt = _Attempt(
                self, model, status, task=task, interview_id=interview_id, prompt_ref=prompt_ref
            )
            error: str | None = "cancelled"  # unless the stream reaches an outcome below
            outage = False
            try:
                # A started async generator must be closed when abandoned, or it leaks its socket.
                async with aclosing(self._provider.stream(model, messages)) as chunks:
                    while True:
                        limit = self._ttft_timeout_s if not attempt.output else self._timeout_s
                        chunk = await asyncio.wait_for(anext(chunks, None), limit)
                        if chunk is None:
                            break
                        if isinstance(chunk, Usage):
                            attempt.usage = chunk
                            continue
                        if attempt.ttft_ms is None:
                            attempt.ttft_ms = attempt.elapsed_ms()
                        attempt.output += chunk
                        yield chunk
                error = None if attempt.output.strip() else "empty_response"
            except TimeoutError:
                error, outage = "timeout", True
            except ProviderError as exc:
                error, outage = exc.code, exc.retryable
                if not exc.retryable:
                    raise
            finally:
                self._note(model, error, outage)
                await attempt.finish(messages, error)
            if error is None:
                return
            if attempt.output.strip():  # the listener already heard part of it: can't restart
                raise AllModelsFailedError(f"{model} broke mid-stream: {error}")
        raise AllModelsFailedError(f"no model answered for task {task}")

    async def structured[T: BaseModel](
        self,
        task: LLMTask,
        messages: Sequence[LLMMessage],
        schema: type[T],
        *,
        interview_id: UUID | None,
        prompt_ref: PromptRef,
    ) -> T:
        for model, status in self._candidates(task):
            for _ in range(STRUCTURED_ATTEMPTS_PER_MODEL):
                attempt = _Attempt(
                    self, model, status, task=task, interview_id=interview_id, prompt_ref=prompt_ref
                )
                result: T | None = None
                error: str | None = "cancelled"
                outage = False
                try:
                    attempt.output, attempt.usage = await asyncio.wait_for(
                        self._provider.complete(model, messages, schema), self._timeout_s
                    )
                    result = schema.model_validate_json(attempt.output)
                    error = None
                except TimeoutError:
                    error, outage = "timeout", True
                except ValidationError:
                    error = "invalid_output"
                except ProviderError as exc:
                    error, outage = exc.code, exc.retryable
                    if not exc.retryable:
                        raise
                finally:
                    self._note(model, error, outage)
                    await attempt.finish(messages, error)
                if result is not None:
                    return result
                if error != "invalid_output":
                    break
        raise AllModelsFailedError(f"no model answered for task {task}")

    def _candidates(self, task: LLMTask) -> Iterator[tuple[str, str]]:
        """The chain's models whose circuit allows a call, checked lazily as we fall back."""
        for i, model in enumerate(self._routes.get(task, ())):
            if self._breaker(model).allows():
                yield model, "ok" if i == 0 else "fallback"

    def _breaker(self, model: str) -> _Breaker:
        return self._breakers.setdefault(provider_of(model), _Breaker(self.monotonic))

    def _note(self, model: str, error: str | None, outage: bool) -> None:
        # Only outages count. Bad output, bad requests and hang-ups say nothing about uptime.
        if error is None:
            self._breaker(model).succeeded()
        elif outage:
            self._breaker(model).failed()

    async def report(self, call: LLMCall, messages: Sequence[LLMMessage], output: str) -> None:
        """Trace and meter a call. Never lets an observability failure reach the interview."""
        try:
            if self._tracer is not None:
                redacted = [
                    m.model_copy(update={"content": redact_pii(m.content)}) for m in messages
                ]
                call.langfuse_trace_id = self._tracer.trace(call, redacted, redact_pii(output))
        except Exception:
            log.exception("llm_trace_failed")
        try:
            await self._recorder.record(call)
        except Exception:
            log.exception("llm_metering_failed")
