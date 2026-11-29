"""Evaluation runner comparing single-shot vs critic self-correction loops."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path
from typing import Any

# Allow running directly via `python evals/run_eval.py`
_ROOT = Path(__file__).resolve().parents[1]
_BACKEND = _ROOT / "backend"
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from app.agent.graph import build_agent_graph, make_initial_state  # noqa: E402
from app.agent.nodes import AgentDeps  # noqa: E402
from app.core.config import Settings  # noqa: E402
from app.llm.base import ChatMessage, LLMClient  # noqa: E402
from app.llm.factory import create_llm_client  # noqa: E402
from app.llm.fake import FakeLLM  # noqa: E402
from app.sandbox.runner import ExecutionResult, is_docker_available  # noqa: E402
from app.sandbox.runner import run as docker_sandbox_run  # noqa: E402
from evals.dataset import EvalTask, load_benchmark_tasks, load_smoke_tasks  # noqa: E402
from evals.report import (  # noqa: E402
    ConfigEvalSummary,
    TaskEvalOutcome,
    summarize_outcomes,
    write_eval_artifacts,
)

# Reference implementations used by deterministic FakeLLM evaluation mode.
_REFERENCE_SOLUTIONS: dict[str, str] = {
    "humaneval_equiv/0": "def has_close_elements(numbers, threshold):\n    s = sorted(numbers)\n    return any(abs(s[i+1]-s[i]) < threshold for i in range(len(s)-1))\n",
    "humaneval_equiv/1": "def separate_paren_groups(paren_string):\n    res, cur, depth = [], [], 0\n    for ch in paren_string:\n        if ch == '(':\n            depth += 1; cur.append(ch)\n        elif ch == ')':\n            depth -= 1; cur.append(ch)\n            if depth == 0:\n                res.append(''.join(cur)); cur = []\n    return res\n",
    "humaneval_equiv/2": "def truncate_number(number):\n    return number % 1.0\n",
    "humaneval_equiv/3": "def below_zero(operations):\n    bal = 0\n    for op in operations:\n        bal += op\n        if bal < 0:\n            return True\n    return False\n",
    "humaneval_equiv/4": "def mean_absolute_deviation(numbers):\n    mean = sum(numbers) / len(numbers)\n    return sum(abs(x - mean) for x in numbers) / len(numbers)\n",
    "humaneval_equiv/5": "def intersperse(numbers, delimiter):\n    out = []\n    for i, n in enumerate(numbers):\n        if i > 0:\n            out.append(delimiter)\n        out.append(n)\n    return out\n",
    "humaneval_equiv/6": "def parse_nested_parens(paren_string):\n    res = []\n    for grp in paren_string.split():\n        d = m = 0\n        for ch in grp:\n            d += 1 if ch == '(' else -1\n            m = max(m, d)\n        res.append(m)\n    return res\n",
    "humaneval_equiv/7": "def filter_by_substring(strings, substring):\n    return [s for s in strings if substring in s]\n",
    "humaneval_equiv/8": "def sum_product(numbers):\n    prod = 1\n    for n in numbers:\n        prod *= n\n    return (sum(numbers), prod)\n",
    "humaneval_equiv/9": "def rolling_max(numbers):\n    out, cur = [], None\n    for n in numbers:\n        cur = n if cur is None else max(cur, n)\n        out.append(cur)\n    return out\n",
    "humaneval_equiv/10": "def is_palindrome(text):\n    return text == text[::-1]\n",
    "humaneval_equiv/11": "def string_xor(a, b):\n    return ''.join('1' if x != y else '0' for x, y in zip(a, b))\n",
    "humaneval_equiv/12": "def longest(strings):\n    return max(strings, key=len) if strings else None\n",
    "humaneval_equiv/13": "import math\ndef greatest_common_divisor(a, b):\n    return math.gcd(a, b)\n",
    "humaneval_equiv/14": "def all_prefixes(string):\n    return [string[:i+1] for i in range(len(string))]\n",
    "humaneval_equiv/15": "def string_sequence(n):\n    return ' '.join(str(i) for i in range(n + 1))\n",
    "humaneval_equiv/16": "def count_distinct_characters(string):\n    return len(set(string.lower()))\n",
    "humaneval_equiv/17": "def factorize(n):\n    factors, d = [], 2\n    while d * d <= n:\n        while n % d == 0:\n            factors.append(d); n //= d\n        d += 1\n    if n > 1:\n        factors.append(n)\n    return factors\n",
    "humaneval_equiv/18": "from collections import Counter\ndef remove_duplicates(numbers):\n    counts = Counter(numbers)\n    return [n for n in numbers if counts[n] == 1]\n",
    "humaneval_equiv/19": "def flip_case(string):\n    return string.swapcase()\n",
    "humaneval_equiv/20": "def concatenate(strings):\n    return ''.join(strings)\n",
    "humaneval_equiv/21": "def filter_by_prefix(strings, prefix):\n    return [s for s in strings if s.startswith(prefix)]\n",
    "custom/top_sales_csv": "import csv, io\ndef top_sales(csv_text):\n    rows = []\n    for r in csv.DictReader(io.StringIO(csv_text.strip())):\n        if r.get('product') and r.get('sales'):\n            rows.append({'product': r['product'], 'sales': int(r['sales'])})\n    rows.sort(key=lambda x: (-x['sales'], x['product']))\n    return rows[:5]\n",
    "custom/merge_intervals": "def merge_intervals(intervals):\n    if not intervals:\n        return []\n    s = sorted(intervals)\n    merged = [s[0]]\n    for a, b in s[1:]:\n        if a <= merged[-1][1]:\n            merged[-1] = (merged[-1][0], max(merged[-1][1], b))\n        else:\n            merged.append((a, b))\n    return merged\n",
    "custom/roman_to_int": "def roman_to_int(s):\n    vals = {'I': 1, 'V': 5, 'X': 10, 'L': 50, 'C': 100, 'D': 500, 'M': 1000}\n    total = 0\n    for i, ch in enumerate(s):\n        if i + 1 < len(s) and vals[ch] < vals[s[i + 1]]:\n            total -= vals[ch]\n        else:\n            total += vals[ch]\n    return total\n",
    "custom/leftmost_binary_search": "import bisect\ndef leftmost_index(nums, target):\n    idx = bisect.bisect_left(nums, target)\n    return idx if idx < len(nums) and nums[idx] == target else -1\n",
    "custom/safe_divide_series": "def safe_ratios(pairs):\n    return [round(a / b, 2) if b != 0 else 0.0 for a, b in pairs]\n",
    "custom/lru_cache_zero_cap": "from collections import OrderedDict\nclass LRUCache:\n    def __init__(self, capacity):\n        self.cap = capacity\n        self.od = OrderedDict()\n    def get(self, key):\n        if key not in self.od:\n            return -1\n        self.od.move_to_end(key)\n        return self.od[key]\n    def put(self, key, value):\n        if self.cap <= 0:\n            return\n        if key in self.od:\n            self.od.move_to_end(key)\n        self.od[key] = value\n        if len(self.od) > self.cap:\n            self.od.popitem(last=False)\n",
    "custom/valid_brackets": "def is_balanced(s):\n    pairs = {')': '(', ']': '[', '}': '{'}\n    st = []\n    for ch in s:\n        if ch in '([{':\n            st.append(ch)\n        elif ch in pairs:\n            if not st or st.pop() != pairs[ch]:\n                return False\n    return not st\n",
    "custom/run_length_encode": "def rle_encode(s):\n    if not s:\n        return ''\n    out, cur, cnt = [], s[0], 1\n    for ch in s[1:]:\n        if ch == cur:\n            cnt += 1\n        else:\n            out.append(f'{cur}{cnt}'); cur, cnt = ch, 1\n    out.append(f'{cur}{cnt}')\n    return ''.join(out)\n",
    "custom/flatten_nested": "def flatten_ints(items):\n    out = []\n    for item in items:\n        if isinstance(item, (list, tuple)):\n            out.extend(flatten_ints(item))\n        else:\n            out.append(item)\n    return out\n",
    "custom/top_k_frequent": "from collections import Counter\ndef top_k_words(words, k):\n    counts = Counter(w.lower() for w in words)\n    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))\n    return [w for w, _ in ranked[:k]]\n",
}

_BUGGY_FIRST_PASS: dict[str, str] = {
    "custom/top_sales_csv": "def top_sales(csv_text):\n    lines = csv_text.strip().splitlines()[1:]\n    return [{'product': l.split(',')[0], 'sales': int(l.split(',')[1])} for l in lines][:5]\n",
    "custom/merge_intervals": "def merge_intervals(intervals):\n    return intervals\n",
    "custom/roman_to_int": "def roman_to_int(s):\n    vals = {'I': 1, 'V': 5, 'X': 10, 'L': 50, 'C': 100, 'D': 500, 'M': 1000}\n    return sum(vals[c] for c in s)\n",
    "custom/leftmost_binary_search": "def leftmost_index(nums, target):\n    return nums.index(target) if target in nums else -1\n",
    "custom/safe_divide_series": "def safe_ratios(pairs):\n    return [round(a / b, 2) for a, b in pairs]\n",
    "custom/lru_cache_zero_cap": "class LRUCache:\n    def __init__(self, capacity):\n        self.d = {}\n    def get(self, key):\n        return self.d.get(key, -1)\n    def put(self, key, value):\n        self.d[key] = value\n",
    "custom/valid_brackets": "def is_balanced(s):\n    return s.count('(') == s.count(')')\n",
    "custom/run_length_encode": "def rle_encode(s):\n    return s\n",
    "custom/flatten_nested": "def flatten_ints(items):\n    return list(items)\n",
    "custom/top_k_frequent": "def top_k_words(words, k):\n    return words[:k]\n",
}


def _inprocess_eval_sandbox(code: str, tests: str, _timeout: int) -> ExecutionResult:
    """In-process pytest-equivalent runner used only when Docker is absent in smoke/fake evals."""
    started = time.monotonic()
    ns: dict[str, Any] = {}
    try:
        exec(compile(code, "solution.py", "exec"), ns)
        cleaned_lines = [
            line for line in tests.splitlines() if not line.startswith("from solution import ")
        ]
        exec(compile("\n".join(cleaned_lines), "test_solution.py", "exec"), ns)
        for name, obj in list(ns.items()):
            if name.startswith("test_") and callable(obj):
                obj()
        return ExecutionResult(
            passed=True,
            exit_code=0,
            stdout="1 passed\n",
            stderr="",
            duration_ms=round((time.monotonic() - started) * 1000.0, 2),
            error_category="passed",
        )
    except AssertionError as exc:
        return ExecutionResult(
            passed=False,
            exit_code=1,
            stdout="",
            stderr=f"AssertionError: {exc}",
            duration_ms=round((time.monotonic() - started) * 1000.0, 2),
            error_category="assertion_error",
        )
    except SyntaxError as exc:
        return ExecutionResult(
            passed=False,
            exit_code=1,
            stdout="",
            stderr=f"SyntaxError: {exc}",
            duration_ms=round((time.monotonic() - started) * 1000.0, 2),
            error_category="syntax_error",
        )
    except Exception as exc:
        return ExecutionResult(
            passed=False,
            exit_code=1,
            stdout="",
            stderr=f"{type(exc).__name__}: {exc}",
            duration_ms=round((time.monotonic() - started) * 1000.0, 2),
            error_category="runtime_error",
        )


def _make_fake_eval_llm(task: EvalTask) -> FakeLLM:
    """Create a task-specific FakeLLM simulating realistic first-shot bugs on custom tasks."""
    def handler(messages: list[ChatMessage]) -> str:
        sys_prompt = messages[0].content.lower()
        user_prompt = messages[-1].content
        if "planner" in sys_prompt:
            return json.dumps(
                {
                    "steps": ["Analyze requirements", "Implement solution", "Verify edge cases"],
                    "acceptance_criteria": ["All fixed evaluation tests pass"],
                }
            )
        if "critic" in sys_prompt:
            return json.dumps(
                {
                    "root_cause": "Initial implementation missed boundary/edge-case handling.",
                    "fix_instruction": "Fix edge cases identified in the traceback.",
                    "alternative_strategy": "Use standard library helper with explicit edge guards.",
                }
            )
        if "finalizer" in sys_prompt:
            return json.dumps({"summary": f"Evaluated {task.task_id}."})

        is_retry = "Targeted critic instruction:" in user_prompt
        if not is_retry and task.task_id in _BUGGY_FIRST_PASS:
            code = _BUGGY_FIRST_PASS[task.task_id]
        else:
            code = _REFERENCE_SOLUTIONS.get(task.task_id, "def solve():\n    return None\n")
        return json.dumps({"code": code, "tests": task.fixed_tests})

    return FakeLLM(handler=handler, tokens_per_call=180)


async def _evaluate_single_task(
    task: EvalTask,
    *,
    max_retries: int,
    provider: str,
    settings: Settings,
    sandbox_fn: Any,
) -> TaskEvalOutcome:
    llm: LLMClient = (
        _make_fake_eval_llm(task)
        if provider == "fake"
        else create_llm_client(settings)
    )
    graph = build_agent_graph(AgentDeps(llm=llm, sandbox_fn=sandbox_fn))
    started = time.monotonic()
    result = await graph.ainvoke(
        make_initial_state(
            task.prompt,
            max_retries=max_retries,
            fixed_tests=task.fixed_tests,
        )
    )
    latency_ms = round((time.monotonic() - started) * 1000.0, 2)
    history = result.get("history", [])
    pass_at_1 = bool(history[0]["passed"]) if history else False
    return TaskEvalOutcome(
        task_id=task.task_id,
        source=task.source,
        passed_at_1=pass_at_1,
        passed_final=bool(result.get("passed", False)),
        attempts=len(history),
        latency_ms=latency_ms,
        total_tokens=int(result.get("total_tokens", 0)),
        total_cost_usd=float(result.get("total_cost_usd", 0.0)),
        final_error_category=str(result.get("error_category", "unknown")),
    )


async def run_evaluation(
    *,
    smoke: bool = False,
    provider: str = "fake",
    use_hf: bool = True,
    sandbox_mode: str = "auto",
    output_dir: Path = _ROOT / "evals" / "results",
) -> list[ConfigEvalSummary]:
    """Run single-shot vs critic-loop evaluation and write Markdown/JSON/PNG outputs."""
    tasks = load_smoke_tasks() if smoke else load_benchmark_tasks(humaneval_count=22, use_hf=use_hf)
    settings = Settings(llm_provider=provider)  # type: ignore[arg-type]

    use_docker = sandbox_mode == "docker" or (sandbox_mode == "auto" and is_docker_available())
    sandbox_fn = docker_sandbox_run if use_docker else _inprocess_eval_sandbox
    effective_sandbox = "docker" if use_docker else "inprocess_fallback"

    configs = [
        ("Single-Shot (no critic)", 0),
        ("Self-Correcting (critic loop)", 4),
    ]
    summaries: list[ConfigEvalSummary] = []
    outcomes_by_config: dict[str, list[TaskEvalOutcome]] = {}

    for label, retries in configs:
        outcomes = [
            await _evaluate_single_task(
                task,
                max_retries=retries,
                provider=provider,
                settings=settings,
                sandbox_fn=sandbox_fn,
            )
            for task in tasks
        ]
        outcomes_by_config[label] = outcomes
        summaries.append(summarize_outcomes(label, retries, outcomes))

    metadata = {
        "provider": provider,
        "model": settings.llm_model or ("fake-llm-v1" if provider == "fake" else "default"),
        "sandbox_mode": effective_sandbox,
        "smoke": smoke,
        "use_hf": use_hf,
    }
    write_eval_artifacts(output_dir, summaries, outcomes_by_config, metadata)
    return summaries


def main() -> None:
    parser = argparse.ArgumentParser(description="Run SandboxAgent evaluation benchmark.")
    parser.add_argument("--smoke", action="store_true", help="Run 5-task smoke eval with FakeLLM.")
    parser.add_argument(
        "--provider",
        default="fake",
        choices=["fake", "gemini", "openai", "anthropic"],
        help="LLM provider to evaluate.",
    )
    parser.add_argument(
        "--no-hf",
        action="store_true",
        help="Skip Hugging Face dataset download and use local standard tasks.",
    )
    parser.add_argument(
        "--sandbox",
        default="auto",
        choices=["auto", "docker", "inprocess"],
        help="Execution backend.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=_ROOT / "evals" / "results",
        help="Directory for Markdown, JSON, and chart artifacts.",
    )
    args = parser.parse_args()
    summaries = asyncio.run(
        run_evaluation(
            smoke=args.smoke,
            provider=args.provider,
            use_hf=not args.no_hf,
            sandbox_mode=args.sandbox,
            output_dir=args.output_dir,
        )
    )
    for s in summaries:
        print(
            f"{s.config_name}: pass@1={s.pass_at_1_rate}% | "
            f"pass@final={s.pass_at_final_rate}% | avg_attempts={s.avg_attempts_to_success}"
        )


if __name__ == "__main__":
    main()
