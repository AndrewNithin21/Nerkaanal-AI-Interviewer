from functools import lru_cache
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """API configuration, read from environment variables (see `.env.example`)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: Literal["local", "test", "staging", "production"] = "local"
    log_level: str = "INFO"
    web_origin: str = "http://localhost:3000"
    database_url: str = "postgresql+asyncpg://nerkaanal:nerkaanal@localhost:5432/nerkaanal"
    redis_url: str = "redis://localhost:6379/0"

    mock_providers: bool = False
    anthropic_api_key: SecretStr = SecretStr("")
    openai_api_key: SecretStr = SecretStr("")
    gemini_api_key: SecretStr = SecretStr("")
    # Comma-separated fallback chains of LiteLLM model names, primary first.
    llm_model_turn: str = ""
    llm_model_analyze: str = ""
    llm_turn_ttft_timeout_ms: int = 3000

    langfuse_public_key: str = ""
    langfuse_secret_key: SecretStr = SecretStr("")
    langfuse_host: str = "https://cloud.langfuse.com"


@lru_cache
def get_settings() -> Settings:
    return Settings()
