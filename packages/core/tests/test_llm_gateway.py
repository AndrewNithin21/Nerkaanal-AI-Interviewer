"""Agreed seam: LLMGateway.stream / .structured, with a fake provider."""

import asyncio
from collections.abc import Sequence

import pytest
from pydantic import BaseModel

from nerkaanal_core.domain import LLMCall, LLMMessage, LLMTask, PromptRef, new_id
from nerkaanal_core.fakes import FakeLLM
from nerkaanal_core.llm_gateway import LLMGateway
from nerkaanal_core.ports import AllModelsFailedError, ProviderError

PRIMARY, FALLBACK = "acme/fast", "globex/fast"
MESSAGES = [LLMMessage(role="user", content="hello")]
PROMPT = PromptRef(name="interviewer_directive", version=3)


class Verdict(BaseModel):
    label: str


class Recorder:
    def __init__(self) -> None:
        self.calls: list[LLMCall] = []

    async def record(self, call: LLMCall) -> None:
        self.calls.append(call)


class BrokenRecorder:
    async def record(self, call: LLMCall) -> None:
        raise ConnectionError("database down")


class SpyTracer:
    def __init__(self) -> None:
        self.sent: list[str] = []

    def trace(self, call: LLMCall, messages: Sequence[LLMMessage], output: str) -> str | None:
        self.sent += [*(m.content for m in messages), output]
        return "trace-1"


class FakeTime:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


def gateway(
    provider: FakeLLM,
    recorder: Recorder | BrokenRecorder | None = None,
    **kwargs: object,
) -> LLMGateway:
    return LLMGateway(
        provider,
        {LLMTask.TURN: [PRIMARY, FALLBACK], LLMTask.ANALYZE: [PRIMARY, FALLBACK]},
        recorder or Recorder(),
        **kwargs,  # type: ignore[arg-type]
    )


async def say(gw: LLMGateway, task: LLMTask = LLMTask.TURN) -> str:
    parts = [p async for p in gw.stream(task, MESSAGES, interview_id=None, prompt_ref=PROMPT)]
    return "".join(parts)


async def test_streams_from_the_primary_model_and_meters_the_call() -> None:
    recorder = Recorder()
    interview_id = new_id()
    gw = gateway(FakeLLM(replies=["Good answer."]), recorder)

    parts = [
        p
        async for p in gw.stream(
            LLMTask.TURN, MESSAGES, interview_id=interview_id, prompt_ref=PROMPT
        )
    ]

    assert "".join(parts) == "Good answer."
    assert len(parts) > 1
    [call] = recorder.calls
    assert (call.status, call.provider, call.model) == ("ok", "acme", PRIMARY)
    assert call.interview_id == interview_id
    assert (call.prompt_name, call.prompt_version) == ("interviewer_directive", "3")
    assert call.output_tokens > 0
    assert call.cost_usd > 0
    assert call.ttft_ms is not None


async def test_falls_back_when_the_primary_fails_and_records_it() -> None:
    recorder = Recorder()
    gw = gateway(FakeLLM(replies=["ok"], failing={PRIMARY}), recorder)

    assert await say(gw) == "ok"

    assert [(c.model, c.status, c.error_code) for c in recorder.calls] == [
        (PRIMARY, "error", "server_error"),
        (FALLBACK, "fallback", None),
    ]


async def test_falls_back_when_the_first_token_is_too_slow() -> None:
    recorder = Recorder()
    gw = gateway(FakeLLM(replies=["ok"], slow={PRIMARY}), recorder, ttft_timeout_s=0.01)

    assert await say(gw) == "ok"
    assert recorder.calls[0].error_code == "timeout"


async def test_falls_back_when_the_primary_answers_with_nothing() -> None:
    recorder = Recorder()
    gw = gateway(FakeLLM(replies=["", "ok"]), recorder)

    assert await say(gw) == "ok"
    assert recorder.calls[0].error_code == "empty_response"


async def test_a_stream_that_breaks_midway_is_an_error_and_is_not_restarted() -> None:
    recorder = Recorder()
    gw = gateway(FakeLLM(replies=["one two three"], breaks_midway={PRIMARY}), recorder)
    received: list[str] = []

    async def listen() -> None:
        async for part in gw.stream(LLMTask.TURN, MESSAGES, interview_id=None, prompt_ref=PROMPT):
            received.append(part)

    with pytest.raises(AllModelsFailedError):
        await listen()

    assert "".join(received) == "one "
    assert [c.status for c in recorder.calls] == ["error"]


async def test_a_bad_request_is_not_retried_on_another_model() -> None:
    recorder = Recorder()
    provider = FakeLLM(failing={PRIMARY}, error=ProviderError("bad_request", retryable=False))

    with pytest.raises(ProviderError, match="bad_request"):
        await say(gateway(provider, recorder))
    assert len(recorder.calls) == 1


async def test_raises_when_every_model_fails() -> None:
    with pytest.raises(AllModelsFailedError):
        await say(gateway(FakeLLM(failing={PRIMARY, FALLBACK})))


async def test_raises_when_no_model_is_configured_for_the_task() -> None:
    with pytest.raises(AllModelsFailedError):
        await say(gateway(FakeLLM()), LLMTask.EVALUATE)


async def test_circuit_opens_after_repeated_failures_then_recovers() -> None:
    recorder, time = Recorder(), FakeTime()
    provider = FakeLLM(default_reply="ok", failing={PRIMARY})
    gw = gateway(provider, recorder, monotonic=time)
    for _ in range(3):
        await say(gw)

    recorder.calls.clear()
    await say(gw)
    assert [c.model for c in recorder.calls] == [FALLBACK], "open: primary is skipped"

    time.now += 31
    recorder.calls.clear()
    await say(gw)
    assert [c.model for c in recorder.calls] == [PRIMARY, FALLBACK], "half-open: one trial"
    recorder.calls.clear()
    await say(gw)
    assert [c.model for c in recorder.calls] == [FALLBACK], "failed trial re-opens it"

    time.now += 31
    provider.failing.clear()
    recorder.calls.clear()
    await say(gw)
    await say(gw)
    assert [(c.model, c.status) for c in recorder.calls] == [(PRIMARY, "ok"), (PRIMARY, "ok")]


async def test_structured_returns_a_validated_object() -> None:
    gw = gateway(FakeLLM(structured=['{"label": "vague"}']))

    result = await gw.structured(
        LLMTask.ANALYZE, MESSAGES, Verdict, interview_id=None, prompt_ref=PROMPT
    )

    assert result == Verdict(label="vague")


async def test_structured_retries_invalid_output_then_falls_back() -> None:
    recorder = Recorder()
    gw = gateway(FakeLLM(structured=["not json", '{"nope": 1}', '{"label": "ok"}']), recorder)

    result = await gw.structured(
        LLMTask.ANALYZE, MESSAGES, Verdict, interview_id=None, prompt_ref=PROMPT
    )

    assert result.label == "ok"
    assert [(c.model, c.status, c.error_code) for c in recorder.calls] == [
        (PRIMARY, "error", "invalid_output"),
        (PRIMARY, "error", "invalid_output"),
        (FALLBACK, "fallback", None),
    ]


async def test_structured_times_out_and_falls_back() -> None:
    recorder = Recorder()
    gw = gateway(FakeLLM(structured=['{"label": "ok"}'], slow={PRIMARY}), recorder, timeout_s=0.01)

    result = await gw.structured(
        LLMTask.ANALYZE, MESSAGES, Verdict, interview_id=None, prompt_ref=PROMPT
    )

    assert result.label == "ok"
    assert recorder.calls[0].error_code == "timeout"


async def test_traces_are_redacted_and_linked_to_the_metered_call() -> None:
    recorder, tracer = Recorder(), SpyTracer()
    gw = gateway(FakeLLM(replies=["Reach me at bot@example.com"]), recorder, tracer=tracer)
    messages = [LLMMessage(role="user", content="I am a@b.com, +91 98765 43210")]

    async for _ in gw.stream(LLMTask.TURN, messages, interview_id=None, prompt_ref=PROMPT):
        pass

    assert tracer.sent == ["I am [email], [phone]", "Reach me at [email]"]
    assert recorder.calls[0].langfuse_trace_id == "trace-1"


async def test_metering_failure_never_breaks_the_reply() -> None:
    assert await say(gateway(FakeLLM(replies=["ok"]), BrokenRecorder())) == "ok"


async def test_an_abandoned_stream_is_still_metered() -> None:
    recorder = Recorder()
    stream = gateway(FakeLLM(replies=["one two three"]), recorder).stream(
        LLMTask.TURN, MESSAGES, interview_id=None, prompt_ref=PROMPT
    )

    async for _ in stream:
        break
    await stream.aclose()
    await asyncio.sleep(0)

    assert [c.error_code for c in recorder.calls] == ["cancelled"]
