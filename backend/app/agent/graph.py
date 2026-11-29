"""LangGraph state machine wiring for SandboxAgent."""

from __future__ import annotations

from typing import Any, Literal

from langgraph.graph import END, START, StateGraph

from app.agent.nodes import (
    AgentDeps,
    coder_node,
    critic_node,
    executor_node,
    finalizer_node,
    planner_node,
)
from app.agent.state import AgentState


def _route_after_planner(state: AgentState) -> Literal["coder", "finalizer"]:
    if state.get("budget_exceeded", False):
        return "finalizer"
    return "coder"


def _route_after_coder(state: AgentState) -> Literal["executor", "finalizer"]:
    if state.get("budget_exceeded", False):
        return "finalizer"
    return "executor"


def _route_after_executor(state: AgentState) -> Literal["critic", "finalizer"]:
    if state.get("passed", False):
        return "finalizer"
    if state.get("budget_exceeded", False):
        return "finalizer"
    attempt = state.get("attempt", 1)
    max_retries = state.get("max_retries", 4)
    # attempt=1 is the initial shot; retries run while attempt <= max_retries.
    if attempt > max_retries:
        return "finalizer"
    return "critic"


def _route_after_critic(state: AgentState) -> Literal["coder", "finalizer"]:
    if state.get("budget_exceeded", False):
        return "finalizer"
    return "coder"


def build_agent_graph(deps: AgentDeps) -> Any:
    """Compile the LangGraph StateGraph for SandboxAgent."""
    graph: StateGraph[AgentState] = StateGraph(AgentState)

    async def _planner(state: AgentState) -> dict[str, Any]:
        return await planner_node(state, deps)

    async def _coder(state: AgentState) -> dict[str, Any]:
        return await coder_node(state, deps)

    async def _executor(state: AgentState) -> dict[str, Any]:
        return await executor_node(state, deps)

    async def _critic(state: AgentState) -> dict[str, Any]:
        return await critic_node(state, deps)

    async def _finalizer(state: AgentState) -> dict[str, Any]:
        return await finalizer_node(state, deps)

    graph.add_node("planner", _planner)
    graph.add_node("coder", _coder)
    graph.add_node("executor", _executor)
    graph.add_node("critic", _critic)
    graph.add_node("finalizer", _finalizer)

    graph.add_edge(START, "planner")
    graph.add_conditional_edges(
        "planner",
        _route_after_planner,
        {"coder": "coder", "finalizer": "finalizer"},
    )
    graph.add_conditional_edges(
        "coder",
        _route_after_coder,
        {"executor": "executor", "finalizer": "finalizer"},
    )
    graph.add_conditional_edges(
        "executor",
        _route_after_executor,
        {"critic": "critic", "finalizer": "finalizer"},
    )
    graph.add_conditional_edges(
        "critic",
        _route_after_critic,
        {"coder": "coder", "finalizer": "finalizer"},
    )
    graph.add_edge("finalizer", END)

    return graph.compile()


def make_initial_state(
    task: str,
    *,
    max_retries: int = 4,
    token_budget: int = 50_000,
    cost_budget_usd: float = 0.50,
    fixed_tests: str = "",
) -> AgentState:
    """Create a well-typed initial AgentState for invoking the compiled graph."""
    return {
        "task": task,
        "fixed_tests": fixed_tests,
        "plan": [],
        "acceptance_criteria": [],
        "code": "",
        "tests": "",
        "attempt": 0,
        "max_retries": max_retries,
        "history": [],
        "last_error": "",
        "error_history": [],
        "critic_instruction": "",
        "strategy_hint": "",
        "loop_detected": False,
        "static_warnings": [],
        "total_tokens": 0,
        "total_cost_usd": 0.0,
        "token_budget": token_budget,
        "cost_budget_usd": cost_budget_usd,
        "budget_exceeded": False,
        "passed": False,
        "status": "running",
        "final_summary": "",
        "error_category": "",
    }
