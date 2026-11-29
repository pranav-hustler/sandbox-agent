"""Unit tests for LLM adapters and environment-based provider selection."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.config import Settings
from app.llm.anthropic_adapter import AnthropicLLM
from app.llm.base import ChatMessage
from app.llm.factory import create_llm_client
from app.llm.fake import FakeLLM
from app.llm.gemini import GeminiLLM
from app.llm.openai_adapter import OpenAILLM


async def test_gemini_adapter_parses_text_and_usage() -> None:
    mock_client = MagicMock()
    mock_client.aio.models.generate_content = AsyncMock(
        return_value=SimpleNamespace(
            text='{"steps": ["step 1"]}',
            usage_metadata=SimpleNamespace(
                prompt_token_count=40,
                candidates_token_count=20,
                total_token_count=60,
            ),
        )
    )
    adapter = GeminiLLM(api_key="test-key", model="gemini-2.5-flash", client=mock_client)
    resp = await adapter.complete(
        [
            ChatMessage(role="system", content="Be concise."),
            ChatMessage(role="user", content="Plan this."),
        ]
    )

    assert resp.provider == "gemini"
    assert resp.content == '{"steps": ["step 1"]}'
    assert resp.total_tokens == 60
    assert resp.cost_usd > 0


async def test_openai_adapter_parses_choice_and_usage() -> None:
    mock_client = MagicMock()
    mock_client.chat.completions.create = AsyncMock(
        return_value=SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content='{"ok": true}'))],
            usage=SimpleNamespace(prompt_tokens=30, completion_tokens=15, total_tokens=45),
        )
    )
    adapter = OpenAILLM(api_key="sk-test", model="gpt-4o-mini", client=mock_client)
    resp = await adapter.complete([ChatMessage(role="user", content="Hi")])

    assert resp.provider == "openai"
    assert resp.content == '{"ok": true}'
    assert resp.total_tokens == 45


async def test_anthropic_adapter_separates_system_prompt() -> None:
    mock_client = MagicMock()
    mock_client.messages.create = AsyncMock(
        return_value=SimpleNamespace(
            content=[SimpleNamespace(type="text", text='{"summary": "done"}')],
            usage=SimpleNamespace(input_tokens=50, output_tokens=25),
        )
    )
    adapter = AnthropicLLM(api_key="ant-test", model="claude-3-5-haiku-latest", client=mock_client)
    resp = await adapter.complete(
        [
            ChatMessage(role="system", content="System rules"),
            ChatMessage(role="user", content="Summarize"),
        ]
    )

    assert resp.provider == "anthropic"
    assert resp.content == '{"summary": "done"}'
    assert resp.total_tokens == 75
    call_kwargs = mock_client.messages.create.call_args.kwargs
    assert call_kwargs["system"] == "System rules"
    assert call_kwargs["messages"] == [{"role": "user", "content": "Summarize"}]


def test_factory_selects_fake_by_default_and_validates_keys() -> None:
    client = create_llm_client(Settings(llm_provider="fake"))
    assert isinstance(client, FakeLLM)

    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        create_llm_client(Settings(llm_provider="gemini", gemini_api_key=""))

    with pytest.raises(ValueError, match="OPENAI_API_KEY"):
        create_llm_client(Settings(llm_provider="openai", openai_api_key=""))

    with pytest.raises(ValueError, match="ANTHROPIC_API_KEY"):
        create_llm_client(Settings(llm_provider="anthropic", anthropic_api_key=""))
