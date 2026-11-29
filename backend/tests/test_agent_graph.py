"""End-to-end LangGraph state machine tests using FakeLLM and simulated sandboxes."""

from __future__ import annotations

import json

from app.agent.graph import build_agent_graph, make_initial_state
from app.agent.nodes import AgentDeps
from app.llm.base import ChatMessage
from app.llm.fake import FakeLLM
from app.sandbox.runner import ExecutionResult


def _sandbox_from_code(code: str, tests: str, _timeout: int) -> ExecutionResult:
    """Deterministic simulated sandbox executing simple Python snippets safely in-process."""
    ns: dict[str, object] = {}
    try:
        exec(compile(code, "solution.py", "exec"), ns)
        if "def solve" in tests or "assert " in tests:
            cleaned_tests = tests.replace("from solution import ", "# ")
            exec(compile(cleaned_tests, "test_solution.py", "exec"), ns)
            for name, fn in list(ns.items()):
                if name.startswith("test_") and callable(fn):
                    fn()
        return ExecutionResult(
            passed=True,
            exit_code=0,
            stdout="tests passed\n",
            stderr="",
            duration_ms=5.0,
            error_category="passed",
        )
    except AssertionError as exc:
        return ExecutionResult(
            passed=False,
            exit_code=1,
            stdout="",
            stderr=f"AssertionError: {exc}",
            duration_ms=5.0,
            error_category="assertion_error",
        )
    except Exception as exc:
        return ExecutionResult(
            passed=False,
            exit_code=1,
            stdout="",
            stderr=f"{type(exc).__name__}: {exc}",
            duration_ms=5.0,
            error_category="runtime_error",
        )


async def test_graph_passes_on_first_attempt() -> None:
    llm = FakeLLM(
        [
            json.dumps({"steps": ["Implement add"], "acceptance_criteria": ["add(2,3)==5"]}),
            json.dumps(
                {
                    "code": "def add(a: int, b: int) -> int:\n    return a + b\n",
                    "tests": (
                        "from solution import add\n"
                        "def test_add():\n    assert add(2, 3) == 5\n"
                    ),
                }
            ),
            json.dumps({"summary": "Passed on the first attempt."}),
        ]
    )
    graph = build_agent_graph(AgentDeps(llm=llm, sandbox_fn=_sandbox_from_code))
    result = await graph.ainvoke(make_initial_state("Write add(a, b)"))

    assert result["status"] == "passed"
    assert result["passed"] is True
    assert len(result["history"]) == 1


async def test_graph_self_corrects_via_critic_loop() -> None:
    llm = FakeLLM(
        [
            # Planner
            json.dumps({"steps": ["Sum squares"], "acceptance_criteria": ["Handles negatives"]}),
            # Coder attempt 1 (buggy: subtracts instead of adds)
            json.dumps(
                {
                    "code": "def add(a: int, b: int) -> int:\n    return a - b\n",
                    "tests": (
                        "from solution import add\n"
                        "def test_add():\n    assert add(2, 3) == 5, 'expected 5'\n"
                    ),
                }
            ),
            # Critic 1
            json.dumps(
                {
                    "root_cause": "Used subtraction instead of addition.",
                    "fix_instruction": "Replace `a - b` with `a + b`.",
                    "alternative_strategy": "",
                }
            ),
            # Coder attempt 2 (fixed)
            json.dumps(
                {
                    "code": "def add(a: int, b: int) -> int:\n    return a + b\n",
                    "tests": (
                        "from solution import add\n"
                        "def test_add():\n    assert add(2, 3) == 5, 'expected 5'\n"
                    ),
                }
            ),
            # Finalizer
            json.dumps({"summary": "Fixed subtraction bug on attempt 2."}),
        ]
    )
    graph = build_agent_graph(AgentDeps(llm=llm, sandbox_fn=_sandbox_from_code))
    result = await graph.ainvoke(make_initial_state("Write add(a, b)"))

    assert result["status"] == "passed"
    assert len(result["history"]) == 2
    assert result["history"][0]["passed"] is False
    assert "Used subtraction" in result["history"][0]["critic_notes"]
    assert result["history"][1]["passed"] is True


async def test_graph_loop_detection_triggers_strategy_change() -> None:
    def handler(messages: list[ChatMessage]) -> str:
        sys_prompt = messages[0].content.lower()
        user_prompt = messages[-1].content
        if "planner" in sys_prompt:
            return json.dumps({"steps": ["Compute"], "acceptance_criteria": ["Correct output"]})
        if "critic" in sys_prompt:
            if "repeated twice" in user_prompt.lower():
                return json.dumps(
                    {
                        "root_cause": "Repeated ZeroDivisionError in naive approach",
                        "fix_instruction": "Guard zero denominator before dividing",
                        "alternative_strategy": "Return 0.0 explicitly when denominator is 0",
                    }
                )
            return json.dumps(
                {
                    "root_cause": "Division failed",
                    "fix_instruction": "Check divisor",
                    "alternative_strategy": "",
                }
            )
        if "finalizer" in sys_prompt:
            return json.dumps({"summary": "Recovered after loop detection strategy shift."})
        if "LOOP DETECTED" in user_prompt:
            return json.dumps(
                {
                    "code": (
                        "def safe_div(a: float, b: float) -> float:\n"
                        "    return 0.0 if b == 0 else a / b\n"
                    ),
                    "tests": (
                        "from solution import safe_div\n"
                        "def test_div():\n    assert safe_div(4, 0) == 0.0\n"
                    ),
                }
            )
        return json.dumps(
            {
                "code": "def safe_div(a: float, b: float) -> float:\n    return a / b\n",
                "tests": (
                    "from solution import safe_div\n"
                    "def test_div():\n    assert safe_div(4, 0) == 0.0\n"
                ),
            }
        )

    deps = AgentDeps(llm=FakeLLM(handler=handler), sandbox_fn=_sandbox_from_code)
    graph = build_agent_graph(deps)
    result = await graph.ainvoke(make_initial_state("Safe division", max_retries=4))

    assert result["status"] == "passed"
    assert len(result["history"]) == 3
    assert result["history"][2]["strategy_changed"] is True


async def test_graph_single_shot_respects_max_retries_zero() -> None:
    llm = FakeLLM(
        [
            json.dumps({"steps": ["Step"], "acceptance_criteria": ["Crit"]}),
            json.dumps(
                {
                    "code": "def bad():\n    return 1\n",
                    "tests": "from solution import bad\ndef test_bad():\n    assert bad() == 2\n",
                }
            ),
            json.dumps({"summary": "Single shot failed."}),
        ]
    )
    graph = build_agent_graph(AgentDeps(llm=llm, sandbox_fn=_sandbox_from_code))
    result = await graph.ainvoke(make_initial_state("Bad", max_retries=0))

    assert result["status"] == "failed"
    assert len(result["history"]) == 1


async def test_graph_stops_when_token_budget_exceeded() -> None:
    llm = FakeLLM(tokens_per_call=200)
    graph = build_agent_graph(AgentDeps(llm=llm, sandbox_fn=_sandbox_from_code))
    result = await graph.ainvoke(make_initial_state("Task", token_budget=250))

    assert result["status"] == "budget_exceeded"
    assert result["budget_exceeded"] is True
