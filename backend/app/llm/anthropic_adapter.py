"""Anthropic Claude LLM adapter."""

from __future__ import annotations

from typing import Any, cast

from anthropic import AsyncAnthropic
from anthropic.types import MessageParam

from app.llm.base import ChatMessage, LLMClient, LLMResponse, estimate_cost_usd


class AnthropicLLM(LLMClient):
    """LLMClient adapter backed by AsyncAnthropic."""

    provider_name = "anthropic"

    def __init__(
        self,
        api_key: str,
        model: str = "claude-3-5-haiku-latest",
        *,
        client: Any | None = None,
    ) -> None:
        self.model = model or "claude-3-5-haiku-latest"
        self._client = client if client is not None else AsyncAnthropic(api_key=api_key)

    async def complete(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float = 0.0,
    ) -> LLMResponse:
        """Invoke Anthropic Messages API asynchronously."""
        system_prompt = "\n\n".join(m.content for m in messages if m.role == "system")
        convo = cast(
            list[MessageParam],
            [
                {"role": m.role, "content": m.content}
                for m in messages
                if m.role in {"user", "assistant"}
            ],
        )
        response = await self._client.messages.create(
            model=self.model,
            max_tokens=2048,
            system=system_prompt,
            messages=convo,
        )
        text_blocks = [
            getattr(block, "text", "")
            for block in response.content
            if getattr(block, "type", "") == "text"
        ]
        usage = getattr(response, "usage", None)
        in_tokens = int(getattr(usage, "input_tokens", 0) or 0)
        out_tokens = int(getattr(usage, "output_tokens", 0) or 0)
        total = in_tokens + out_tokens
        return LLMResponse(
            content="\n".join(text_blocks),
            input_tokens=in_tokens,
            output_tokens=out_tokens,
            total_tokens=total,
            cost_usd=estimate_cost_usd(in_tokens, out_tokens, 0.80, 4.00),
            model=self.model,
            provider=self.provider_name,
        )
