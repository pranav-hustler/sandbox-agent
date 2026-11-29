"""Unit tests for the evaluation dataset loader and reporting metrics."""

from __future__ import annotations

import json
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from evals.dataset import load_benchmark_tasks, load_smoke_tasks  # noqa: E402
from evals.report import TaskEvalOutcome, summarize_outcomes, write_eval_artifacts  # noqa: E402


def test_benchmark_loader_returns_at_least_30_tasks() -> None:
    tasks = load_benchmark_tasks(humaneval_count=22, use_hf=False)
    assert len(tasks) == 32
    custom = [t for t in tasks if t.requires_self_correction]
    assert len(custom) == 10


def test_smoke_loader_returns_5_tasks() -> None:
    assert len(load_smoke_tasks()) == 5


def test_summarize_outcomes_and_write_artifacts(tmp_path: Path) -> None:
    outcomes = [
        TaskEvalOutcome(
            task_id="t1",
            source="humaneval_equiv",
            passed_at_1=True,
            passed_final=True,
            attempts=1,
            latency_ms=10.0,
            total_tokens=300,
            total_cost_usd=0.0003,
            final_error_category="passed",
        ),
        TaskEvalOutcome(
            task_id="t2",
            source="custom",
            passed_at_1=False,
            passed_final=True,
            attempts=2,
            latency_ms=20.0,
            total_tokens=600,
            total_cost_usd=0.0006,
            final_error_category="passed",
        ),
    ]
    summary = summarize_outcomes("Self-Correcting", 4, outcomes)
    assert summary.pass_at_1_rate == 50.0
    assert summary.pass_at_final_rate == 100.0
    assert summary.avg_attempts_to_success == 1.5

    write_eval_artifacts(
        tmp_path,
        [summary],
        {"Self-Correcting": outcomes},
        {"provider": "fake", "model": "fake-llm-v1", "sandbox_mode": "inprocess_fallback"},
    )
    assert (tmp_path / "eval_results.md").exists()
    assert (tmp_path / "eval_comparison.png").exists()
    data = json.loads((tmp_path / "eval_results.json").read_text(encoding="utf-8"))
    assert data["summaries"][0]["pass_at_final_rate"] == 100.0
