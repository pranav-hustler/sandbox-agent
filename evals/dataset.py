"""Benchmark task loaders: Hugging Face HumanEval + 10 custom self-correction tasks."""

from __future__ import annotations

from datasets import load_dataset
from pydantic import BaseModel


class EvalTask(BaseModel):
    """Single evaluation benchmark task with ground-truth pytest suite."""

    task_id: str
    source: str
    prompt: str
    fixed_tests: str
    requires_self_correction: bool = False


def load_custom_self_correction_tasks() -> list[EvalTask]:
    """Return 10 custom tasks engineered to require edge-case self-correction."""
    return [
        EvalTask(
            task_id="custom/top_sales_csv",
            source="custom",
            requires_self_correction=True,
            prompt=(
                "Write a function `top_sales(csv_text: str) -> list[dict[str, str | int]]` "
                "that parses CSV text with columns `product,sales`, handles quoted commas and "
                "invalid/empty lines gracefully, sorts numerically by `sales` descending "
                "(tie-breaking by `product` ascending), and returns the top 5 rows with `sales` as int."
            ),
            fixed_tests=(
                "from solution import top_sales\n\n"
                "def test_top_sales_edge_cases():\n"
                "    csv_data = (\n"
                "        'product,sales\\n'\n"
                "        '\"Widget, Pro\",120\\n'\n"
                "        'Alpha,20\\n'\n"
                "        'Beta,120\\n'\n"
                "        'Gamma,5\\n'\n"
                "        'Delta,50\\n'\n"
                "        'Epsilon,90\\n'\n"
                "        '\\n'\n"
                "    )\n"
                "    res = top_sales(csv_data)\n"
                "    assert len(res) == 5\n"
                "    assert res[0] == {'product': 'Beta', 'sales': 120}\n"
                "    assert res[1] == {'product': 'Widget, Pro', 'sales': 120}\n"
                "    assert res[2]['sales'] == 90\n"
            ),
        ),
        EvalTask(
            task_id="custom/merge_intervals",
            source="custom",
            requires_self_correction=True,
            prompt=(
                "Write `merge_intervals(intervals: list[tuple[int, int]]) -> list[tuple[int, int]]` "
                "that merges touching or overlapping closed intervals, handling unsorted and empty inputs."
            ),
            fixed_tests=(
                "from solution import merge_intervals\n\n"
                "def test_merge_intervals():\n"
                "    assert merge_intervals([]) == []\n"
                "    assert merge_intervals([(5, 7), (1, 3), (3, 5)]) == [(1, 7)]\n"
                "    assert merge_intervals([(8, 10), (1, 2)]) == [(1, 2), (8, 10)]\n"
            ),
        ),
        EvalTask(
            task_id="custom/roman_to_int",
            source="custom",
            requires_self_correction=True,
            prompt=(
                "Write `roman_to_int(s: str) -> int` converting a valid Roman numeral string "
                "(handling subtractive pairs IV, IX, XL, XC, CD, CM) to an integer."
            ),
            fixed_tests=(
                "from solution import roman_to_int\n\n"
                "def test_roman():\n"
                "    assert roman_to_int('III') == 3\n"
                "    assert roman_to_int('MCMXCIV') == 1994\n"
                "    assert roman_to_int('XLII') == 42\n"
            ),
        ),
        EvalTask(
            task_id="custom/leftmost_binary_search",
            source="custom",
            requires_self_correction=True,
            prompt=(
                "Write `leftmost_index(nums: list[int], target: int) -> int` returning the "
                "smallest index of `target` in sorted `nums`, or -1 if absent."
            ),
            fixed_tests=(
                "from solution import leftmost_index\n\n"
                "def test_leftmost():\n"
                "    assert leftmost_index([1, 2, 2, 2, 5], 2) == 1\n"
                "    assert leftmost_index([], 2) == -1\n"
                "    assert leftmost_index([2, 2], 2) == 0\n"
            ),
        ),
        EvalTask(
            task_id="custom/safe_divide_series",
            source="custom",
            requires_self_correction=True,
            prompt=(
                "Write `safe_ratios(pairs: list[tuple[float, float]]) -> list[float]` "
                "returning `a / b` rounded to 2 decimals, or `0.0` whenever `b == 0`."
            ),
            fixed_tests=(
                "from solution import safe_ratios\n\n"
                "def test_safe_ratios():\n"
                "    assert safe_ratios([(10, 2), (5, 0), (1, 3)]) == [5.0, 0.0, 0.33]\n"
            ),
        ),
        EvalTask(
            task_id="custom/lru_cache_zero_cap",
            source="custom",
            requires_self_correction=True,
            prompt=(
                "Implement class `LRUCache(capacity: int)` with `get(key: int) -> int` "
                "(-1 if missing) and `put(key: int, value: int) -> None`, including capacity == 0."
            ),
            fixed_tests=(
                "from solution import LRUCache\n\n"
                "def test_lru():\n"
                "    c0 = LRUCache(0)\n"
                "    c0.put(1, 10)\n"
                "    assert c0.get(1) == -1\n"
                "    c = LRUCache(2)\n"
                "    c.put(1, 1)\n"
                "    c.put(2, 2)\n"
                "    assert c.get(1) == 1\n"
                "    c.put(3, 3)\n"
                "    assert c.get(2) == -1\n"
            ),
        ),
        EvalTask(
            task_id="custom/valid_brackets",
            source="custom",
            requires_self_correction=True,
            prompt=(
                "Write `is_balanced(s: str) -> bool` checking balanced `()[]{}` ignoring "
                "non-bracket characters."
            ),
            fixed_tests=(
                "from solution import is_balanced\n\n"
                "def test_balanced():\n"
                "    assert is_balanced('([a + b])') is True\n"
                "    assert is_balanced('([)]') is False\n"
                "    assert is_balanced(']') is False\n"
            ),
        ),
        EvalTask(
            task_id="custom/run_length_encode",
            source="custom",
            requires_self_correction=True,
            prompt=(
                "Write `rle_encode(s: str) -> str` returning run-length encoding like 'aaabbc' -> 'a3b2c1', "
                "and '' -> ''."
            ),
            fixed_tests=(
                "from solution import rle_encode\n\n"
                "def test_rle():\n"
                "    assert rle_encode('') == ''\n"
                "    assert rle_encode('aaabbc') == 'a3b2c1'\n"
                "    assert rle_encode('z') == 'z1'\n"
            ),
        ),
        EvalTask(
            task_id="custom/flatten_nested",
            source="custom",
            requires_self_correction=True,
            prompt=(
                "Write `flatten_ints(items: list[object]) -> list[int]` recursively flattening "
                "arbitrarily nested lists/tuples of ints while preserving order."
            ),
            fixed_tests=(
                "from solution import flatten_ints\n\n"
                "def test_flatten():\n"
                "    assert flatten_ints([1, [2, (3, [4])], []]) == [1, 2, 3, 4]\n"
            ),
        ),
        EvalTask(
            task_id="custom/top_k_frequent",
            source="custom",
            requires_self_correction=True,
            prompt=(
                "Write `top_k_words(words: list[str], k: int) -> list[str]` returning the k most "
                "frequent case-insensitive words, tie-broken alphabetically."
            ),
            fixed_tests=(
                "from solution import top_k_words\n\n"
                "def test_top_k():\n"
                "    assert top_k_words(['Apple', 'banana', 'apple', 'Banana', 'cherry'], 2) == ['apple', 'banana']\n"
                "    assert top_k_words([], 3) == []\n"
            ),
        ),
    ]


def load_humaneval_tasks(limit: int = 22) -> list[EvalTask]:
    """Load HumanEval tasks from Hugging Face `datasets` (`openai/openai_humaneval`)."""
    ds = load_dataset("openai/openai_humaneval", split="test")
    tasks: list[EvalTask] = []
    for row in ds.select(range(min(limit, len(ds)))):
        entry_point = str(row["entry_point"])
        test_harness = (
            f"from solution import {entry_point}\n\n"
            f"{row['test']}\n\n"
            f"def test_humaneval():\n"
            f"    check({entry_point})\n"
        )
        tasks.append(
            EvalTask(
                task_id=str(row["task_id"]),
                source="humaneval",
                prompt=str(row["prompt"]),
                fixed_tests=test_harness,
                requires_self_correction=False,
            )
        )
    return tasks


def load_offline_standard_tasks(limit: int = 22) -> list[EvalTask]:
    """Deterministic fallback standard coding tasks matching HumanEval-style structure."""
    specs: list[tuple[str, str, str]] = [
        (
            "humaneval_equiv/0",
            "Write `has_close_elements(numbers: list[float], threshold: float) -> bool` returning True if any two numbers are closer than threshold.",
            "from solution import has_close_elements\ndef test_f():\n    assert has_close_elements([1.0, 2.0, 3.9, 4.0], 0.3) is True\n    assert has_close_elements([1.0, 2.0, 3.0], 0.3) is False\n",
        ),
        (
            "humaneval_equiv/1",
            "Write `separate_paren_groups(paren_string: str) -> list[str]` splitting balanced top-level paren groups while ignoring spaces.",
            "from solution import separate_paren_groups\ndef test_f():\n    assert separate_paren_groups('( ) (( )) (( )( ))') == ['()', '(())', '(()())']\n",
        ),
        (
            "humaneval_equiv/2",
            "Write `truncate_number(number: float) -> float` returning the decimal part of a positive float.",
            "from solution import truncate_number\ndef test_f():\n    assert abs(truncate_number(3.5) - 0.5) < 1e-6\n",
        ),
        (
            "humaneval_equiv/3",
            "Write `below_zero(operations: list[int]) -> bool` returning True if running balance drops below 0.",
            "from solution import below_zero\ndef test_f():\n    assert below_zero([1, 2, -4, 5]) is True\n    assert below_zero([1, 2, -3]) is False\n",
        ),
        (
            "humaneval_equiv/4",
            "Write `mean_absolute_deviation(numbers: list[float]) -> float`.",
            "from solution import mean_absolute_deviation\ndef test_f():\n    assert abs(mean_absolute_deviation([1.0, 2.0, 3.0]) - 2/3) < 1e-6\n",
        ),
        (
            "humaneval_equiv/5",
            "Write `intersperse(numbers: list[int], delimiter: int) -> list[int]`.",
            "from solution import intersperse\ndef test_f():\n    assert intersperse([1, 2, 3], 4) == [1, 4, 2, 4, 3]\n    assert intersperse([], 4) == []\n",
        ),
        (
            "humaneval_equiv/6",
            "Write `parse_nested_parens(paren_string: str) -> list[int]` returning max nesting depth per space-separated group.",
            "from solution import parse_nested_parens\ndef test_f():\n    assert parse_nested_parens('(()()) ((())) ()') == [2, 3, 1]\n",
        ),
        (
            "humaneval_equiv/7",
            "Write `filter_by_substring(strings: list[str], substring: str) -> list[str]`.",
            "from solution import filter_by_substring\ndef test_f():\n    assert filter_by_substring(['abc', 'bacd', 'cde'], 'a') == ['abc', 'bacd']\n",
        ),
        (
            "humaneval_equiv/8",
            "Write `sum_product(numbers: list[int]) -> tuple[int, int]` returning (sum, product) with (0, 1) for empty.",
            "from solution import sum_product\ndef test_f():\n    assert sum_product([]) == (0, 1)\n    assert sum_product([1, 2, 3, 4]) == (10, 24)\n",
        ),
        (
            "humaneval_equiv/9",
            "Write `rolling_max(numbers: list[int]) -> list[int]`.",
            "from solution import rolling_max\ndef test_f():\n    assert rolling_max([1, 2, 3, 2, 3, 4, 2]) == [1, 2, 3, 3, 3, 4, 4]\n",
        ),
        (
            "humaneval_equiv/10",
            "Write `is_palindrome(text: str) -> bool`.",
            "from solution import is_palindrome\ndef test_f():\n    assert is_palindrome('aba') is True\n    assert is_palindrome('abc') is False\n",
        ),
        (
            "humaneval_equiv/11",
            "Write `string_xor(a: str, b: str) -> str` for equal-length binary strings.",
            "from solution import string_xor\ndef test_f():\n    assert string_xor('010', '110') == '100'\n",
        ),
        (
            "humaneval_equiv/12",
            "Write `longest(strings: list[str]) -> str | None`.",
            "from solution import longest\ndef test_f():\n    assert longest([]) is None\n    assert longest(['a', 'bb', 'cc']) == 'bb'\n",
        ),
        (
            "humaneval_equiv/13",
            "Write `greatest_common_divisor(a: int, b: int) -> int`.",
            "from solution import greatest_common_divisor\ndef test_f():\n    assert greatest_common_divisor(25, 15) == 5\n",
        ),
        (
            "humaneval_equiv/14",
            "Write `all_prefixes(string: str) -> list[str]`.",
            "from solution import all_prefixes\ndef test_f():\n    assert all_prefixes('abc') == ['a', 'ab', 'abc']\n",
        ),
        (
            "humaneval_equiv/15",
            "Write `string_sequence(n: int) -> str` returning space-delimited 0..n inclusive.",
            "from solution import string_sequence\ndef test_f():\n    assert string_sequence(5) == '0 1 2 3 4 5'\n",
        ),
        (
            "humaneval_equiv/16",
            "Write `count_distinct_characters(string: str) -> int` (case-insensitive).",
            "from solution import count_distinct_characters\ndef test_f():\n    assert count_distinct_characters('xyzXYZ') == 3\n",
        ),
        (
            "humaneval_equiv/17",
            "Write `factorize(n: int) -> list[int]` returning prime factors in ascending order.",
            "from solution import factorize\ndef test_f():\n    assert factorize(70) == [2, 5, 7]\n",
        ),
        (
            "humaneval_equiv/18",
            "Write `remove_duplicates(numbers: list[int]) -> list[int]` removing elements occurring more than once.",
            "from solution import remove_duplicates\ndef test_f():\n    assert remove_duplicates([1, 2, 3, 2, 4]) == [1, 3, 4]\n",
        ),
        (
            "humaneval_equiv/19",
            "Write `flip_case(string: str) -> str`.",
            "from solution import flip_case\ndef test_f():\n    assert flip_case('Hello') == 'hELLO'\n",
        ),
        (
            "humaneval_equiv/20",
            "Write `concatenate(strings: list[str]) -> str`.",
            "from solution import concatenate\ndef test_f():\n    assert concatenate(['a', 'b', 'c']) == 'abc'\n",
        ),
        (
            "humaneval_equiv/21",
            "Write `filter_by_prefix(strings: list[str], prefix: str) -> list[str]`.",
            "from solution import filter_by_prefix\ndef test_f():\n    assert filter_by_prefix(['abc', 'bcd', 'array'], 'a') == ['abc', 'array']\n",
        ),
    ]
    return [
        EvalTask(task_id=tid, source="humaneval_equiv", prompt=prompt, fixed_tests=tests)
        for tid, prompt, tests in specs[:limit]
    ]


def load_benchmark_tasks(
    *,
    humaneval_count: int = 22,
    use_hf: bool = True,
) -> list[EvalTask]:
    """Load >= 30 evaluation tasks combining HumanEval and 10 custom self-correction tasks."""
    if use_hf:
        try:
            standard = load_humaneval_tasks(limit=humaneval_count)
        except Exception:
            standard = load_offline_standard_tasks(limit=humaneval_count)
    else:
        standard = load_offline_standard_tasks(limit=humaneval_count)

    custom = load_custom_self_correction_tasks()
    return [*standard, *custom]


def load_smoke_tasks() -> list[EvalTask]:
    """Return a deterministic 5-task subset for fast CI smoke evaluations."""
    standard = load_offline_standard_tasks(limit=3)
    custom = load_custom_self_correction_tasks()[:2]
    return [*standard, *custom]
