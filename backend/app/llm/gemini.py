"""Google Gemini LLM adapter."""

from __future__ import annotations

from typing import Any

from google import genai
from google.genai import types

from app.llm.base import ChatMessage, LLMClient, LLMResponse, estimate_cost_usd


class GeminiLLM(LLMClient):
    """LLMClient adapter backed by the google-genai SDK."""

    provider_name = "gemini"

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-2.5-flash",
        *,
        client: Any | None = None,
    ) -> None:
        self.model = model or "gemini-2.5-flash"
        self._client = client if client is not None else genai.Client(api_key=api_key)

    async def complete(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float = 0.0,
    ) -> LLMResponse:
        """Invoke Gemini generate_content asynchronously."""
        system_parts = [m.content for m in messages if m.role == "system"]
        user_contents = [
            f"{m.role.upper()}: {m.content}" for m in messages if m.role != "system"
        ]
        config = types.GenerateContentConfig(
            system_instruction="\n\n".join(system_parts) if system_parts else None,
            temperature=temperature,
        )
        response = await self._client.aio.models.generate_content(
            model=self.model,
            contents="\n\n".join(user_contents),
            config=config,
        )
        text = getattr(response, "text", None) or ""
        usage = getattr(response, "usage_metadata", None)
        in_tokens = int(getattr(usage, "prompt_token_count", 0) or 0)
        out_tokens = int(getattr(usage, "candidates_token_count", 0) or 0)
        total = int(getattr(usage, "total_token_count", in_tokens + out_tokens) or 0)
        return LLMResponse(
            content=text,
            input_tokens=in_tokens,
            output_tokens=out_tokens,
            total_tokens=total,
            cost_usd=estimate_cost_usd(in_tokens, out_tokens, 0.15, 0.60),
            model=self.model,
            provider=self.provider_name,
        )
