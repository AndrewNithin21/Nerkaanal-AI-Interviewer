"""Task-routed LLM access with fallback, circuit breaking, metering and tracing (ADR-0006)."""

from nerkaanal_core.llm_gateway.gateway import LLMGateway

__all__ = ["LLMGateway"]
