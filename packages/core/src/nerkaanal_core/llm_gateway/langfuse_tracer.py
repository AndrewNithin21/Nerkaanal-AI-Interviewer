from collections.abc import Sequence

from langfuse import Langfuse

from nerkaanal_core.domain import LLMCall, LLMMessage


class LangfuseTracer:
    """Sends one generation per LLM call. The gateway has already redacted the text."""

    def __init__(self, client: Langfuse) -> None:
        self._client = client

    def trace(self, call: LLMCall, messages: Sequence[LLMMessage], output: str) -> str | None:
        generation = self._client.start_observation(
            name=call.task.value,
            as_type="generation",
            model=call.model,
            input=[{"role": m.role, "content": m.content} for m in messages],
            output=output,
            metadata={
                "interview_id": str(call.interview_id),
                "prompt": f"{call.prompt_name}@{call.prompt_version}",
                "status": call.status,
                "latency_ms": call.latency_ms,
            },
            usage_details={
                "input": call.input_tokens,
                "output": call.output_tokens,
                "cache_read_input_tokens": call.cached_tokens,
            },
            cost_details={"total": call.cost_usd},
        )
        generation.end()
        return generation.trace_id
