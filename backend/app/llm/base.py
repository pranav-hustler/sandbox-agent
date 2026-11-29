"""Provider-agnostic LLM interfaces and budget tracking."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Literal

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    """Normalized chat message passed to any LLM adapter."""

    role: Literal["system", "user", "assistant"]
    content: str


class LLMResponse(BaseModel):
    """Normalized completion payload with token and cost accounting."""

    content: str
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)
    cost_usd: float = Field(default=0.0, ge=0.0)
    model: str = "unknown"
    provider: str = "unknown"


class BudgetExceededError(RuntimeError):
    """Raised when a run exceeds its configured token or cost ceiling."""


class LLMClient(ABC):
    """Abstract base class for provider-agnostic LLM adapters."""

    provider_name: str = "abstract"

    @abstractmethod
    async def complete(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float = 0.0,
    ) -> LLMResponse:
        """Generate a completion for the given conversation messages."""


def estimate_cost_usd(
    input_tokens: int,
    output_tokens: int,
    input_price_per_1m: float = 0.50,
    output_price_per_1m: float = 1.50,
) -> float:
    """Estimate USD cost from token counts and per-million pricing."""
    cost = (input_tokens * input_price_per_1m + output_tokens * output_price_per_1m) / 1_000_000.0
    return round(cost, 6)
