"""LangGraph node implementations, loop detection, and budget enforcement."""

from __future__ import annotations

import asyncio
import logging
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app.agent.prompts import (
    build_coder_messages,
    build_critic_messages,
    build_finalizer_messages,
    build_planner_messages,
    extract_json_object,
)
from app.agent.state import (
    AgentState,
    AttemptRecord,
    CodePayload,
    CriticPayload,
    FinalizerPayload,
    PlanPayload,
)
from app.llm.base import ChatMessage, LLMClient, LLMResponse
from app.sandbox.ast_check import ASTWarning, check_code_safety
from app.sandbox.runner import ExecutionResult
from app.sandbox.runner import run as default_sandbox_run

logger = logging.getLogger(__name__)

_LINE_NO_RE = re.compile(r"line \d+|:\d+:")
_HEX_ADDR_RE = re.compile(r"0x[0-9a-fA-F]+")
_WHITESPACE_RE = re.compile(r"\s+")


@dataclass(slots=True)
class AgentDeps:
    """Injected runtime dependencies for agent nodes."""

    llm: LLMClient
    sandbox_fn: Callable[[str, str, int], ExecutionResult] = default_sandbox_run
    ast_checker: Callable[[str], list[ASTWarning]] = check_code_safety
    sandbox_timeout: int = 10


def normalize_error_signature(stdout: str, stderr: str, error_category: str) -> str:
    """Reduce execution output to a stable signature for loop detection."""
    combined = f"{stderr}\n{stdout}".strip()
    lines = [line.strip() for line in combined.splitlines() if line.strip()]
    key_lines = [
        line
        for line in lines
        if any(
            marker in line
            for marker in (
                "Error",
                "Exception",
                "FAILED",
                "assert ",
                "Timeout",
                "timeout",
                "Killed",
            )
        )
    ]
    focus = " | ".join(key_lines[-3:]) if key_lines else " | ".join(lines[-3:])
    normalized = _LINE_NO_RE.sub("<line>", focus)
    normalized = _HEX_ADDR_RE.sub("<addr>", normalized)
    normalized = _WHITESPACE_RE.sub(" ", normalized).strip()
    return f"{error_category}:{normalized[:240]}"


def _is_budget_exhausted(state: AgentState) -> bool:
    """Return True if token or USD cost budget has been reached or exceeded."""
    token_budget = state.get("token_budget", 50_000)
    cost_budget = state.get("cost_budget_usd", 0.50)
    total_tokens = state.get("total_tokens", 0)
    total_cost = state.get("total_cost_usd", 0.0)
    return total_tokens >= token_budget or total_cost >= cost_budget


async def _call_llm_with_budget(
    state: AgentState,
    deps: AgentDeps,
    messages: list[ChatMessage],
) -> tuple[LLMResponse | None, dict[str, Any]]:
    """Invoke the LLM while accounting tokens/cost and checking budgets."""
    if _is_budget_exhausted(state):
        return None, {
            "budget_exceeded": True,
            "status": "budget_exceeded",
        }

    response = await deps.llm.complete(messages)
    new_tokens = state.get("total_tokens", 0) + response.total_tokens
    new_cost = round(state.get("total_cost_usd", 0.0) + response.cost_usd, 6)

    token_budget = state.get("token_budget", 50_000)
    cost_budget = state.get("cost_budget_usd", 0.50)
    exceeded = new_tokens > token_budget or new_cost > cost_budget

    accounting: dict[str, Any] = {
        "total_tokens": new_tokens,
        "total_cost_usd": new_cost,
        "budget_exceeded": exceeded,
    }
    if exceeded:
        accounting["status"] = "budget_exceeded"
    return response, accounting


async def planner_node(state: AgentState, deps: AgentDeps) -> dict[str, Any]:
    """Break the user task into concrete implementation steps and acceptance criteria."""
    messages = build_planner_messages(state["task"])
    response, accounting = await _call_llm_with_budget(state, deps, messages)
    if response is None:
        return accounting

    payload = PlanPayload.model_validate(extract_json_object(response.content))
    return {
        **accounting,
        "plan": payload.steps,
        "acceptance_criteria": payload.acceptance_criteria,
        "status": "budget_exceeded" if accounting["budget_exceeded"] else "running",
    }


async def coder_node(state: AgentState, deps: AgentDeps) -> dict[str, Any]:
    """Generate or revise solution code and pytest tests, running AST static checks."""
    if _is_budget_exhausted(state):
        return {"budget_exceeded": True, "status": "budget_exceeded"}

    fixed_tests = state.get("fixed_tests", "")
    messages = build_coder_messages(
        task=state["task"],
        plan=state.get("plan", []),
        acceptance_criteria=state.get("acceptance_criteria", []),
        previous_code=state.get("code", ""),
        previous_tests=state.get("tests", ""),
        critic_instruction=state.get("critic_instruction", ""),
        strategy_hint=state.get("strategy_hint", ""),
        loop_detected=state.get("loop_detected", False),
        fixed_tests=fixed_tests,
    )
    response, accounting = await _call_llm_with_budget(state, deps, messages)
    if response is None:
        return accounting

    payload = CodePayload.model_validate(extract_json_object(response.content))
    effective_tests = fixed_tests or payload.tests

    warnings = deps.ast_checker(payload.code)
    serialized_warnings = [w.model_dump() for w in warnings]
    for warning in warnings:
        logger.warning(
            "AST pre-check warning (%s line %d): %s",
            warning.rule,
            warning.line,
            warning.message,
        )

    return {
        **accounting,
        "code": payload.code,
        "tests": effective_tests,
        "attempt": state.get("attempt", 0) + 1,
        "static_warnings": serialized_warnings,
    }


async def executor_node(state: AgentState, deps: AgentDeps) -> dict[str, Any]:
    """Execute generated code and tests inside the isolated Docker sandbox."""
    result = await asyncio.to_thread(
        deps.sandbox_fn,
        state["code"],
        state["tests"],
        deps.sandbox_timeout,
    )

    attempt_num = state.get("attempt", 1)
    record = AttemptRecord(
        attempt=attempt_num,
        code=state["code"],
        tests=state["tests"],
        passed=result.passed,
        exit_code=result.exit_code,
        stdout=result.stdout,
        stderr=result.stderr,
        duration_ms=result.duration_ms,
        timed_out=result.timed_out,
        truncated=result.truncated,
        error_category=result.error_category,
        ast_warnings=state.get("static_warnings", []),
        strategy_changed=state.get("loop_detected", False),
    )

    history = [*state.get("history", []), record.model_dump()]
    error_history = list(state.get("error_history", []))
    last_error = ""

    if not result.passed:
        last_error = "\n".join(part for part in (result.stderr, result.stdout) if part).strip()
        sig = normalize_error_signature(result.stdout, result.stderr, result.error_category)
        error_history.append(sig)

    return {
        "history": history,
        "passed": result.passed,
        "last_error": last_error,
        "error_history": error_history,
        "error_category": result.error_category,
    }


async def critic_node(state: AgentState, deps: AgentDeps) -> dict[str, Any]:
    """Diagnose execution failure, detect loops, and emit a targeted fix instruction."""
    if _is_budget_exhausted(state):
        return {"budget_exceeded": True, "status": "budget_exceeded"}

    error_history = state.get("error_history", [])
    loop_detected = len(error_history) >= 2 and error_history[-1] in error_history[:-1]

    history = [dict(item) for item in state.get("history", [])]
    latest = history[-1] if history else {}
    previous_strategies = [
        item["critic_notes"] for item in history[:-1] if item.get("critic_notes")
    ]

    messages = build_critic_messages(
        task=state["task"],
        code=state.get("code", ""),
        tests=state.get("tests", ""),
        stdout=str(latest.get("stdout", "")),
        stderr=str(latest.get("stderr", "")),
        error_category=state.get("error_category", "runtime_error"),
        loop_detected=loop_detected,
        previous_strategies=previous_strategies,
    )
    response, accounting = await _call_llm_with_budget(state, deps, messages)
    if response is None:
        return accounting

    payload = CriticPayload.model_validate(extract_json_object(response.content))
    critic_summary = f"[{payload.root_cause}] {payload.fix_instruction}"
    if loop_detected and payload.alternative_strategy:
        critic_summary += f" | Strategy change: {payload.alternative_strategy}"

    if history:
        history[-1]["critic_notes"] = critic_summary

    return {
        **accounting,
        "history": history,
        "critic_instruction": payload.fix_instruction,
        "strategy_hint": payload.alternative_strategy or payload.fix_instruction,
        "loop_detected": loop_detected,
    }


async def finalizer_node(state: AgentState, deps: AgentDeps) -> dict[str, Any]:
    """Produce final status, summary, and complete attempt history."""
    passed = bool(state.get("passed", False))
    budget_exceeded = bool(state.get("budget_exceeded", False))
    if passed:
        final_status = "passed"
    elif budget_exceeded:
        final_status = "budget_exceeded"
    else:
        final_status = "failed"

    attempts = len(state.get("history", []))
    fallback_summary = (
        f"Run finished with status '{final_status}' after {attempts} attempt(s)."
    )

    if budget_exceeded or _is_budget_exhausted(state):
        return {
            "status": final_status,
            "final_summary": f"{fallback_summary} Stopped due to token/cost budget limit.",
        }

    messages = build_finalizer_messages(
        task=state["task"],
        passed=passed,
        attempts=attempts,
        last_error=state.get("last_error", ""),
        status=final_status,
    )
    response, accounting = await _call_llm_with_budget(state, deps, messages)
    if response is None:
        return {"status": final_status, "final_summary": fallback_summary}

    try:
        payload = FinalizerPayload.model_validate(extract_json_object(response.content))
        summary = payload.summary
    except Exception:
        summary = fallback_summary

    return {
        "total_tokens": accounting["total_tokens"],
        "total_cost_usd": accounting["total_cost_usd"],
        "budget_exceeded": budget_exceeded or accounting["budget_exceeded"],
        "status": final_status,
        "final_summary": summary,
    }
