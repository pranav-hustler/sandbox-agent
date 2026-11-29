"""Application settings loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for SandboxAgent."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "SandboxAgent"
    llm_provider: Literal["fake", "gemini", "openai", "anthropic"] = "fake"
    llm_model: str = ""

    gemini_api_key: str = ""
    openai_api_key: str = ""
    anthropic_api_key: str = ""

    max_retries: int = Field(default=4, ge=0, le=10)
    sandbox_timeout: int = Field(default=10, ge=1, le=120)
    sandbox_image: str = "sandbox-agent-runner:latest"
    sandbox_mode: Literal["docker", "auto"] = "docker"

    token_budget: int = Field(default=50_000, ge=100)
    cost_budget_usd: float = Field(default=0.50, ge=0.001)

    database_url: str = "sqlite+aiosqlite:///./sandbox_agent.db"

    rate_limit_requests: int = Field(default=30, ge=1)
    rate_limit_window_seconds: int = Field(default=60, ge=1)
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    static_dir: str = ""


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
