"""Deterministic FakeLLM adapter for unit tests and CI smoke evaluations."""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence

from app.llm.base import ChatMessage, LLMClient, LLMResponse, estimate_cost_usd

ResponseGenerator = Callable[[list[ChatMessage]], str]


class FakeLLM(LLMClient):
    """Scripted LLM client returning deterministic JSON payloads for tests."""

    provider_name = "fake"

    def __init__(
        self,
        responses: Sequence[str] | None = None,
        *,
        handler: ResponseGenerator | None = None,
        tokens_per_call: int = 120,
        model: str = "fake-llm-v1",
    ) -> None:
        self._responses = list(responses) if responses is not None else []
        self._handler = handler
        self._tokens_per_call = tokens_per_call
        self.model = model
        self.call_count = 0
        self.recorded_messages: list[list[ChatMessage]] = []

    async def complete(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float = 0.0,
    ) -> LLMResponse:
        """Return the next scripted response or invoke the dynamic handler."""
        self.recorded_messages.append(messages)
        idx = self.call_count
        self.call_count += 1

        if self._handler is not None:
            content = self._handler(messages)
        elif idx < len(self._responses):
            content = self._responses[idx]
        else:
            content = self._default_response(messages)

        in_tokens = self._tokens_per_call // 2
        out_tokens = self._tokens_per_call - in_tokens
        return LLMResponse(
            content=content,
            input_tokens=in_tokens,
            output_tokens=out_tokens,
            total_tokens=self._tokens_per_call,
            cost_usd=estimate_cost_usd(in_tokens, out_tokens),
            model=self.model,
            provider=self.provider_name,
        )

    @staticmethod
    def _default_response(messages: list[ChatMessage]) -> str:
        """Infer the active workflow node from the system prompt and emit valid JSON."""
        system_prompt = messages[0].content.lower() if messages else ""
        user_prompt = messages[-1].content if messages else ""
        is_top_sales = "top_sales" in user_prompt.lower() or "sales" in user_prompt.lower()
        is_brackets = "bracket" in user_prompt.lower() or "is_balanced" in user_prompt.lower()
        is_intervals = "interval" in user_prompt.lower() or "merge_intervals" in user_prompt.lower()
        is_retry = "Targeted critic instruction:" in user_prompt

        if "planner" in system_prompt:
            if is_top_sales:
                return json.dumps(
                    {
                        "steps": [
                            "Parse CSV text using csv.DictReader to handle quoted fields",
                            "Convert sales values to integers and skip blank rows",
                            "Sort numerically descending and return the top 5 rows",
                        ],
                        "acceptance_criteria": [
                            "Handles quoted commas inside product names",
                            "Sorts numerically rather than lexicographically",
                            "Returns at most 5 rows",
                        ],
                    }
                )
            if is_brackets:
                return json.dumps(
                    {
                        "steps": [
                            "Maintain a stack for opening brackets (, [, {",
                            "Match closing brackets and ignore non-bracket characters",
                        ],
                        "acceptance_criteria": [
                            "Handles interleaved brackets like ([)] -> False",
                            "Ignores arithmetic symbols inside brackets",
                        ],
                    }
                )
            if is_intervals:
                return json.dumps(
                    {
                        "steps": [
                            "Sort intervals by start time ascending",
                            "Merge consecutive intervals when next.start <= current.end",
                        ],
                        "acceptance_criteria": [
                            "Handles empty list and touching intervals",
                            "Preserves disjoint intervals in sorted order",
                        ],
                    }
                )
            return json.dumps(
                {
                    "steps": [
                        "Parse input and validate edge cases",
                        "Implement core logic cleanly",
                        "Write pytest unit tests",
                    ],
                    "acceptance_criteria": [
                        "All pytest assertions pass",
                        "Handles empty and boundary inputs",
                    ],
                }
            )
        if "critic" in system_prompt:
            if is_top_sales:
                return json.dumps(
                    {
                        "root_cause": (
                            "Naive str.split(',') broke on quoted commas and sorted "
                            "lexicographically instead of numerically by sales."
                        ),
                        "fix_instruction": (
                            "Use csv.DictReader(io.StringIO(...)) and sort numerically "
                            "by -int(r['sales'])."
                        ),
                        "alternative_strategy": "Switch to Python's stdlib csv module.",
                    }
                )
            if is_brackets:
                return json.dumps(
                    {
                        "root_cause": (
                            "Counting parentheses misses interleaved nesting like '([)]'."
                        ),
                        "fix_instruction": "Use a LIFO stack mapping closing brackets to openers.",
                        "alternative_strategy": "Replace counter logic with stack-based parser.",
                    }
                )
            if is_intervals:
                return json.dumps(
                    {
                        "root_cause": "Returned unsorted intervals without merging overlaps.",
                        "fix_instruction": (
                            "Sort intervals first, then merge when start <= prev_end."
                        ),
                        "alternative_strategy": "Sort-and-sweep greedy interval merge.",
                    }
                )
            return json.dumps(
                {
                    "root_cause": "Assertion or edge-case mismatch in previous implementation.",
                    "fix_instruction": "Adjust logic to satisfy failing test assertions.",
                    "alternative_strategy": "Use an explicit iterative approach.",
                }
            )
        if "finalizer" in system_prompt:
            return json.dumps(
                {
                    "summary": "Completed task and verified solution inside the isolated sandbox."
                }
            )
        if is_brackets:
            tests = (
                "from solution import is_balanced\n\n"
                "def test_balanced():\n"
                "    assert is_balanced('([a + b])') is True\n"
                "    assert is_balanced('([)]') is False\n"
                "    assert is_balanced(']') is False\n"
            )
            if not is_retry:
                return json.dumps(
                    {
                        "code": (
                            "def is_balanced(s: str) -> bool:\n"
                            "    return s.count('(') == s.count(')')\n"
                        ),
                        "tests": tests,
                    }
                )
            return json.dumps(
                {
                    "code": (
                        "def is_balanced(s: str) -> bool:\n"
                        "    pairs = {')': '(', ']': '[', '}': '{'}\n"
                        "    stack: list[str] = []\n"
                        "    for ch in s:\n"
                        "        if ch in '([{':\n"
                        "            stack.append(ch)\n"
                        "        elif ch in pairs:\n"
                        "            if not stack or stack.pop() != pairs[ch]:\n"
                        "                return False\n"
                        "    return not stack\n"
                    ),
                    "tests": tests,
                }
            )
        if is_intervals:
            tests = (
                "from solution import merge_intervals\n\n"
                "def test_merge():\n"
                "    assert merge_intervals([]) == []\n"
                "    assert merge_intervals([(5, 7), (1, 3), (3, 5)]) == [(1, 7)]\n"
            )
            if not is_retry:
                return json.dumps(
                    {
                        "code": (
                            "def merge_intervals(intervals: list[tuple[int, int]]):\n"
                            "    return intervals\n"
                        ),
                        "tests": tests,
                    }
                )
            return json.dumps(
                {
                    "code": (
                        "def merge_intervals(\n"
                        "    intervals: list[tuple[int, int]],\n"
                        ") -> list[tuple[int, int]]:\n"
                        "    if not intervals:\n"
                        "        return []\n"
                        "    ordered = sorted(intervals)\n"
                        "    merged = [ordered[0]]\n"
                        "    for start, end in ordered[1:]:\n"
                        "        if start <= merged[-1][1]:\n"
                        "            merged[-1] = (merged[-1][0], max(merged[-1][1], end))\n"
                        "        else:\n"
                        "            merged.append((start, end))\n"
                        "    return merged\n"
                    ),
                    "tests": tests,
                }
            )
        if is_top_sales:
            tests = (
                "from solution import top_sales\n\n"
                "def test_top_sales():\n"
                "    csv_data = (\n"
                "        'product,sales\\n'\n"
                "        '\"Widget, Pro\",120\\n'\n"
                "        'Alpha,20\\n'\n"
                "        'Beta,9\\n'\n"
                "        'Gamma,50\\n'\n"
                "        'Delta,80\\n'\n"
                "        'Epsilon,5\\n'\n"
                "    )\n"
                "    res = top_sales(csv_data)\n"
                "    assert len(res) == 5\n"
                "    assert res[0] == {'product': 'Widget, Pro', 'sales': 120}\n"
                "    assert res[1]['sales'] == 80\n"
            )
            if not is_retry:
                buggy_code = (
                    "def top_sales(csv_text: str) -> list[dict[str, object]]:\n"
                    "    lines = csv_text.strip().splitlines()[1:]\n"
                    "    rows = [\n"
                    "        {'product': line.split(',')[0], 'sales': int(line.split(',')[1])}\n"
                    "        for line in lines\n"
                    "    ]\n"
                    "    return sorted(rows, key=lambda r: str(r['sales']), reverse=True)[:5]\n"
                )
                return json.dumps({"code": buggy_code, "tests": tests})
            fixed_code = (
                "import csv\n"
                "import io\n\n"
                "def top_sales(csv_text: str) -> list[dict[str, object]]:\n"
                "    reader = csv.DictReader(io.StringIO(csv_text.strip()))\n"
                "    rows = [\n"
                "        {'product': row['product'], 'sales': int(row['sales'])}\n"
                "        for row in reader\n"
                "        if row.get('product') and row.get('sales')\n"
                "    ]\n"
                "    rows.sort(key=lambda r: int(r['sales']), reverse=True)\n"
                "    return rows[:5]\n"
            )
            return json.dumps({"code": fixed_code, "tests": tests})
        return json.dumps(
            {
                "code": "def solve(x: int) -> int:\n    return x\n",
                "tests": (
                    "from solution import solve\n\n"
                    "def test_solve():\n"
                    "    assert solve(1) == 1\n"
                ),
            }
        )
