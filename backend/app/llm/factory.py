"""Factory for selecting an LLM adapter from application settings."""

from __future__ import annotations

from app.core.config import Settings, get_settings
from app.llm.anthropic_adapter import AnthropicLLM
from app.llm.base import LLMClient
from app.llm.fake import FakeLLM
from app.llm.gemini import GeminiLLM
from app.llm.openai_adapter import OpenAILLM


def create_llm_client(settings: Settings | None = None) -> LLMClient:
    """Instantiate the configured LLMClient adapter."""
    cfg = settings or get_settings()
    provider = cfg.llm_provider

    if provider == "fake":
        return FakeLLM(model=cfg.llm_model or "fake-llm-v1")
    if provider == "gemini":
        if not cfg.gemini_api_key:
            raise ValueError("GEMINI_API_KEY is required when LLM_PROVIDER=gemini")
        return GeminiLLM(api_key=cfg.gemini_api_key, model=cfg.llm_model or "gemini-2.5-flash")
    if provider == "openai":
        if not cfg.openai_api_key:
            raise ValueError("OPENAI_API_KEY is required when LLM_PROVIDER=openai")
        return OpenAILLM(api_key=cfg.openai_api_key, model=cfg.llm_model or "gpt-4o-mini")
    if provider == "anthropic":
        if not cfg.anthropic_api_key:
            raise ValueError("ANTHROPIC_API_KEY is required when LLM_PROVIDER=anthropic")
        return AnthropicLLM(
            api_key=cfg.anthropic_api_key,
            model=cfg.llm_model or "claude-3-5-haiku-latest",
        )
    raise ValueError(f"Unsupported LLM provider: {provider}")
