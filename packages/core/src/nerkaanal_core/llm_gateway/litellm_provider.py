import logging
from collections.abc import AsyncGenerator, Mapping, Sequence
from typing import Any

import litellm
from litellm.exceptions import AuthenticationError, BadRequestError, RateLimitError, Timeout
from pydantic import BaseModel

from nerkaanal_core.domain import LLMMessage
from nerkaanal_core.llm_gateway.gateway import provider_of
from nerkaanal_core.ports import ProviderError, Usage

log = logging.getLogger(__name__)

MAX_TOKENS = 4096  # includes thinking tokens; spoken replies are far shorter


class LiteLLMProvider:
    """Calls models through the LiteLLM SDK. Retries and fallback belong to the gateway."""

    def __init__(self, api_keys: Mapping[str, str]) -> None:
        """`api_keys` maps a LiteLLM provider prefix (`anthropic`, `openai`, ...) to its key."""
        self._api_keys = api_keys

    async def stream(
        self, model: str, messages: Sequence[LLMMessage]
    ) -> AsyncGenerator[str | Usage, None]:
        try:
            response: Any = await litellm.acompletion(
                **self._request(model, messages),
                stream=True,
                stream_options={"include_usage": True},
            )
            async for chunk in response:
                if chunk.choices and (text := chunk.choices[0].delta.content):
                    yield text
                if usage := getattr(chunk, "usage", None):
                    yield _usage(model, usage)
        except Exception as exc:
            raise _provider_error(exc) from exc

    async def complete(
        self, model: str, messages: Sequence[LLMMessage], schema: type[BaseModel]
    ) -> tuple[str, Usage]:
        try:
            response: Any = await litellm.acompletion(
                **self._request(model, messages), response_format=schema
            )
        except Exception as exc:
            raise _provider_error(exc) from exc
        return response.choices[0].message.content or "", _usage(model, response.usage)

    def _request(self, model: str, messages: Sequence[LLMMessage]) -> dict[str, Any]:
        return {
            "model": model,
            "messages": [_message(m) for m in messages],
            "api_key": self._api_keys.get(provider_of(model)),
            "max_tokens": MAX_TOKENS,
            "reasoning_effort": "low",  # live turns and analysis are latency-bound
            "drop_params": True,  # providers without an option ignore it
            "num_retries": 0,
        }


def _message(message: LLMMessage) -> dict[str, Any]:
    if not message.cacheable:
        return {"role": message.role, "content": message.content}
    block = {
        "type": "text",
        "text": message.content,
        "cache_control": {"type": "ephemeral"},  # LiteLLM strips it for other providers
    }
    return {"role": message.role, "content": [block]}


def _usage(model: str, usage: Any) -> Usage:
    details = getattr(usage, "prompt_tokens_details", None)
    try:
        cost_usd = sum(litellm.cost_per_token(model=model, usage_object=usage))
    except Exception:  # LiteLLM has no price for this model; the reply must still go through
        log.warning("llm_model_has_no_price model=%s", model)
        cost_usd = 0.0
    return Usage(
        input_tokens=usage.prompt_tokens,
        output_tokens=usage.completion_tokens,
        cached_tokens=getattr(details, "cached_tokens", None) or 0,
        cost_usd=cost_usd,
    )


def _provider_error(exc: Exception) -> ProviderError:
    if isinstance(exc, Timeout):
        return ProviderError("timeout")
    if isinstance(exc, RateLimitError):
        return ProviderError("rate_limited")
    if isinstance(exc, AuthenticationError):
        return ProviderError("auth_failed")
    if isinstance(exc, BadRequestError):
        return ProviderError("bad_request", retryable=False)
    return ProviderError("server_error")
