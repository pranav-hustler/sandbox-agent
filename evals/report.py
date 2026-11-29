"""Evaluation metric aggregation, Markdown/JSON export, and chart rendering."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from pydantic import BaseModel  # noqa: E402


class TaskEvalOutcome(BaseModel):
    """Outcome for a single task under a single agent configuration."""

    task_id: str
    source: str
    passed_at_1: bool
    passed_final: bool
    attempts: int
    latency_ms: float
    total_tokens: int
    total_cost_usd: float
    final_error_category: str


class ConfigEvalSummary(BaseModel):
    """Aggregate benchmark metrics for one agent configuration."""

    config_name: str
    max_retries: int
    total_tasks: int
    pass_at_1_rate: float
    pass_at_final_rate: float
    avg_attempts_to_success: float
    avg_latency_ms: float
    avg_tokens: float
    avg_cost_usd: float
    failure_breakdown: dict[str, int]


def summarize_outcomes(
    config_name: str,
    max_retries: int,
    outcomes: list[TaskEvalOutcome],
) -> ConfigEvalSummary:
    """Compute aggregate metrics and failure category breakdown."""
    total = len(outcomes)
    if total == 0:
        raise ValueError("Cannot summarize empty outcomes list")

    pass1 = sum(1 for o in outcomes if o.passed_at_1)
    pass_final = sum(1 for o in outcomes if o.passed_final)
    success_attempts = [o.attempts for o in outcomes if o.passed_final]
    avg_attempts = sum(success_attempts) / len(success_attempts) if success_attempts else 0.0

    failures = Counter(
        o.final_error_category or "unknown"
        for o in outcomes
        if not o.passed_final
    )

    return ConfigEvalSummary(
        config_name=config_name,
        max_retries=max_retries,
        total_tasks=total,
        pass_at_1_rate=round(pass1 / total * 100.0, 2),
        pass_at_final_rate=round(pass_final / total * 100.0, 2),
        avg_attempts_to_success=round(avg_attempts, 2),
        avg_latency_ms=round(sum(o.latency_ms for o in outcomes) / total, 2),
        avg_tokens=round(sum(o.total_tokens for o in outcomes) / total, 1),
        avg_cost_usd=round(sum(o.total_cost_usd for o in outcomes) / total, 6),
        failure_breakdown=dict(failures),
    )


def render_markdown_table(summaries: list[ConfigEvalSummary], metadata: dict[str, Any]) -> str:
    """Format before/after comparison table and failure breakdown in Markdown."""
    lines = [
        "# SandboxAgent Evaluation Results",
        "",
        f"- **Provider**: `{metadata.get('provider', 'unknown')}` (`{metadata.get('model', '')}`)",
        f"- **Sandbox Mode**: `{metadata.get('sandbox_mode', 'unknown')}`",
        f"- **Benchmark Size**: {summaries[0].total_tasks} tasks",
        "",
        (
            "| Configuration | Max Retries | pass@1 (%) | pass@final (%) | "
            "Avg Attempts (Success) | Avg Latency (ms) | Avg Tokens | Avg Cost (USD) |"
        ),
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for s in summaries:
        lines.append(
            f"| {s.config_name} | {s.max_retries} | {s.pass_at_1_rate:.1f}% | "
            f"{s.pass_at_final_rate:.1f}% | {s.avg_attempts_to_success:.2f} | "
            f"{s.avg_latency_ms:.1f} | {s.avg_tokens:.1f} | ${s.avg_cost_usd:.5f} |"
        )

    lines.extend(["", "## Failure-Category Breakdown", ""])
    for s in summaries:
        breakdown = ", ".join(f"`{k}`: {v}" for k, v in sorted(s.failure_breakdown.items()))
        lines.append(f"- **{s.config_name}**: {breakdown or 'None (100% passed)'}")
    lines.append("")
    return "\n".join(lines)


def render_comparison_chart(summaries: list[ConfigEvalSummary], output_path: Path) -> None:
    """Render a side-by-side pass@1 vs pass@final bar chart to PNG."""
    labels = [s.config_name for s in summaries]
    pass1_vals = [s.pass_at_1_rate for s in summaries]
    pass_final_vals = [s.pass_at_final_rate for s in summaries]

    x = list(range(len(labels)))
    width = 0.34

    fig, ax = plt.subplots(figsize=(7.5, 4.5), dpi=150)
    bars1 = ax.bar(
        [i - width / 2 for i in x],
        pass1_vals,
        width,
        label="pass@1 (%)",
        color="#64748b",
    )
    bars2 = ax.bar(
        [i + width / 2 for i in x],
        pass_final_vals,
        width,
        label="pass@final (%)",
        color="#4f46e5",
    )

    ax.set_ylabel("Pass Rate (%)")
    ax.set_title("SandboxAgent: Single-Shot vs Critic Self-Correction")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 112)
    ax.grid(axis="y", linestyle="--", alpha=0.3)
    ax.legend()

    for bar in (*bars1, *bars2):
        h = bar.get_height()
        ax.annotate(
            f"{h:.1f}%",
            xy=(bar.get_x() + bar.get_width() / 2, h),
            xytext=(0, 4),
            textcoords="offset points",
            ha="center",
            fontsize=9,
        )

    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path)
    plt.close(fig)


def write_eval_artifacts(
    output_dir: Path,
    summaries: list[ConfigEvalSummary],
    outcomes_by_config: dict[str, list[TaskEvalOutcome]],
    metadata: dict[str, Any],
) -> None:
    """Write Markdown, JSON, and PNG chart artifacts to evals/results/."""
    output_dir.mkdir(parents=True, exist_ok=True)

    md_text = render_markdown_table(summaries, metadata)
    (output_dir / "eval_results.md").write_text(md_text, encoding="utf-8")

    payload = {
        "metadata": metadata,
        "summaries": [s.model_dump() for s in summaries],
        "outcomes": {
            cfg: [o.model_dump() for o in items]
            for cfg, items in outcomes_by_config.items()
        },
    }
    (output_dir / "eval_results.json").write_text(
        json.dumps(payload, indent=2),
        encoding="utf-8",
    )
    render_comparison_chart(summaries, output_dir / "eval_comparison.png")
