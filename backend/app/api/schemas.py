"""Pydantic v2 API schemas for SandboxAgent."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class CreateRunRequest(BaseModel):
    """Validated payload for creating a new SandboxAgent coding run."""

    task: str = Field(..., min_length=3, max_length=4000, description="Natural-language task")
    max_retries: int | None = Field(default=None, ge=0, le=10)
    token_budget: int | None = Field(default=None, ge=100, le=500_000)
    cost_budget_usd: float | None = Field(default=None, gt=0.0, le=50.0)


class AttemptResponse(BaseModel):
    """Serialized attempt record returned by run detail endpoints."""

    attempt: int
    code: str
    tests: str
    passed: bool
    exit_code: int
    stdout: str
    stderr: str
    duration_ms: float
    timed_out: bool
    truncated: bool
    error_category: str
    ast_warnings: list[dict[str, Any]] = Field(default_factory=list)
    critic_notes: str = ""
    strategy_changed: bool = False


class RunSummaryResponse(BaseModel):
    """Compact summary item for run history listing."""

    id: str
    task: str
    status: str
    provider: str
    model: str
    max_retries: int
    total_attempts: int
    passed: bool
    total_tokens: int
    total_cost_usd: float
    duration_ms: float
    created_at: datetime


class RunDetailResponse(RunSummaryResponse):
    """Full run details including plan, final artifacts, and per-attempt history."""

    plan: list[str]
    acceptance_criteria: list[str]
    final_code: str
    final_tests: str
    final_summary: str
    attempts: list[AttemptResponse]


class HealthResponse(BaseModel):
    """Service readiness payload."""

    status: str
    docker_available: bool
    sandbox_mode: str = "docker"
    execution_backend: str = "docker_sandbox"
    llm_provider: str
    version: str = "0.1.0"
