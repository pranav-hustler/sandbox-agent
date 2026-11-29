"""Explicit typed state and structured payloads for the LangGraph agent."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from pydantic import BaseModel, Field


class PlanPayload(BaseModel):
    """Structured output returned by the planner node."""

    steps: list[str] = Field(default_factory=list)
    acceptance_criteria: list[str] = Field(default_factory=list)


class CodePayload(BaseModel):
    """Structured output returned by the coder node."""

    code: str
    tests: str


class CriticPayload(BaseModel):
    """Structured output returned by the critic node."""

    root_cause: str
    fix_instruction: str
    alternative_strategy: str = ""


class FinalizerPayload(BaseModel):
    """Structured output returned by the finalizer node."""

    summary: str


class AttemptRecord(BaseModel):
    """Immutable record for a single generate -> execute -> critique cycle."""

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


class AgentState(TypedDict, total=False):
    """Explicit LangGraph state passed between agent nodes."""

    task: str
    fixed_tests: str
    plan: list[str]
    acceptance_criteria: list[str]
    code: str
    tests: str
    attempt: int
    max_retries: int
    history: list[dict[str, Any]]
    last_error: str
    error_history: list[str]
    critic_instruction: str
    strategy_hint: str
    loop_detected: bool
    static_warnings: list[dict[str, Any]]
    total_tokens: int
    total_cost_usd: float
    token_budget: int
    cost_budget_usd: float
    budget_exceeded: bool
    passed: bool
    status: Literal["running", "passed", "failed", "budget_exceeded"]
    final_summary: str
    error_category: str
