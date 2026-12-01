# ADR-0006: LiteLLM-based provider-agnostic gateway, Claude default

- **Status:** Accepted
- **Date:** 2026-12-01

## Context
LLM providers have outages, rate limits and price changes. Different tasks need different speed and quality tradeoffs. Cost has to be measured per interview.

## Decision
- Wrap the **LiteLLM SDK** in our own `LLMGateway` (`packages/core/llm_gateway`).
- The gateway exposes `stream()` and `structured()` keyed by **task**, not by model.
- Config maps each task to an ordered fallback chain of models. **Anthropic Claude** is the default provider.
- The gateway adds:
  - circuit breakers
  - timeouts
  - prompt caching hints
  - metering (`llm_calls` table)
  - Langfuse tracing
  - demo-mode routing

## Alternatives considered
- **Direct provider SDKs everywhere:** lock-in; duplicated retry and metering code.
- **LiteLLM proxy server:** another deployable on free hosting; the SDK is enough.
- **LangChain chat models:** a heavier abstraction than we need for the call layer.

## Consequences
- Swapping or adding a provider is a config change.
- Provider-specific features (e.g. Anthropic prompt caching) need care so they degrade gracefully on other providers.
