"""OpenAI LLM adapter."""

from __future__ import annotations

from typing import Any, cast

from openai import AsyncOpenAI
from openai.types.chat import ChatCompletionMessageParam

from app.llm.base import ChatMessage, LLMClient, LLMResponse, estimate_cost_usd


class OpenAILLM(LLMClient):
    """LLMClient adapter backed by AsyncOpenAI."""

    provider_name = "openai"

    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4o-mini",
        *,
        client: Any | None = None,
    ) -> None:
        self.model = model or "gpt-4o-mini"
        self._client = client if client is not None else AsyncOpenAI(api_key=api_key)

    async def complete(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float = 0.0,
    ) -> LLMResponse:
        """Invoke OpenAI Chat Completions asynchronously."""
        payload = cast(
            list[ChatCompletionMessageParam],
            [{"role": m.role, "content": m.content} for m in messages],
        )
        response = await self._client.chat.completions.create(
            model=self.model,
            messages=payload,
            temperature=temperature,
        )
        content = response.choices[0].message.content or ""
        usage = getattr(response, "usage", None)
        in_tokens = int(getattr(usage, "prompt_tokens", 0) or 0)
        out_tokens = int(getattr(usage, "completion_tokens", 0) or 0)
        total = int(getattr(usage, "total_tokens", in_tokens + out_tokens) or 0)
        return LLMResponse(
            content=content,
            input_tokens=in_tokens,
            output_tokens=out_tokens,
            total_tokens=total,
            cost_usd=estimate_cost_usd(in_tokens, out_tokens, 0.15, 0.60),
            model=self.model,
            provider=self.provider_name,
        )
