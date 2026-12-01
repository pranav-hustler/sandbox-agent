import { FormEvent, useEffect, useRef, useState } from "react";
import { startRunStream } from "../api/client";
import { AttemptInspector } from "../components/AttemptInspector";
import { CodeDiffViewer } from "../components/CodeDiffViewer";
import { LiveTimeline } from "../components/LiveTimeline";
import type { AttemptRecord, RunDetail, TimelineEvent } from "../types";

interface WorkspacePageProps {
  loadedRun: RunDetail | null;
  onRunCompleted: () => void;
}

const PRESET_TASKS = [
  {
    label: "CSV Top Sales",
    tag: "Self-Correction Demo",
    dot: "bg-emerald-400",
    prompt:
      "Write a function top_sales(csv_text) that parses a CSV and returns the top 5 rows by sales.",
  },
  {
    label: "Balanced Brackets",
    tag: "Stack Refactor",
    dot: "bg-cyan-400",
    prompt:
      "Write is_balanced(s: str) -> bool checking balanced ()[]{} brackets while ignoring non-bracket characters.",
  },
  {
    label: "Merge Intervals",
    tag: "Edge Cases",
    dot: "bg-amber-400",
    prompt:
      "Write merge_intervals(intervals: list[tuple[int, int]]) -> list[tuple[int, int]] merging overlapping closed intervals.",
  },
];

const GUARDRAIL_BADGES = [
  "network_mode=none",
  "256 MB RAM",
  "0.5 CPU",
  "64 PIDs",
  "read_only rootfs",
  "10s Timeout",
  "20 KB Cap",
];

export function WorkspacePage({ loadedRun, onRunCompleted }: WorkspacePageProps) {
  const [task, setTask] = useState(PRESET_TASKS[0].prompt);
  const [maxRetries, setMaxRetries] = useState(4);
  const [isRunning, setIsRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [events, setEvents] = useState<TimelineEvent[]>([]);
  const [plan, setPlan] = useState<string[]>([]);
  const [criteria, setCriteria] = useState<string[]>([]);
  const [attempts, setAttempts] = useState<AttemptRecord[]>([]);
  const [summary, setSummary] = useState<string>("");
  const [finalStatus, setFinalStatus] = useState<string>("");
  const [metrics, setMetrics] = useState<{
    tokens: number;
    cost: number;
    durationMs: number;
  } | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    if (!loadedRun) return;
    setTask(loadedRun.task);
    setMaxRetries(loadedRun.max_retries);
    setPlan(loadedRun.plan);
    setCriteria(loadedRun.acceptance_criteria);
    setAttempts(loadedRun.attempts);
    setSummary(loadedRun.final_summary);
    setFinalStatus(loadedRun.status);
    setMetrics({
      tokens: loadedRun.total_tokens,
      cost: loadedRun.total_cost_usd,
      durationMs: loadedRun.duration_ms,
    });
    setEvents([]);
    setError(null);
  }, [loadedRun]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!task.trim() || isRunning) return;

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setIsRunning(true);
    setError(null);
    setEvents([]);
    setPlan([]);
    setCriteria([]);
    setAttempts([]);
    setSummary("");
    setFinalStatus("running");
    setMetrics(null);

    try {
      await startRunStream(
        { task: task.trim(), max_retries: maxRetries },
        {
          onNodeCompleted: (data) => {
            setEvents((prev) => [
              ...prev,
              {
                id: `${data.node}-${prev.length}`,
                node: data.node,
                attempt: data.attempt,
                status: data.status,
                loopDetected: data.loop_detected,
                totalTokens: data.total_tokens,
                totalCostUsd: data.total_cost_usd,
                criticInstruction: data.critic_instruction,
                timestamp: new Date().toLocaleTimeString(),
              },
            ]);
            setMetrics((prev) => ({
              tokens: data.total_tokens,
              cost: data.total_cost_usd,
              durationMs: prev?.durationMs ?? 0,
            }));
            if (data.plan.length > 0) setPlan(data.plan);
            if (data.acceptance_criteria.length > 0) setCriteria(data.acceptance_criteria);
          },
          onAttemptRecorded: (record) => {
            setAttempts((prev) => {
              const existingIdx = prev.findIndex((item) => item.attempt === record.attempt);
              if (existingIdx >= 0) {
                const updated = [...prev];
                updated[existingIdx] = record;
                return updated;
              }
              return [...prev, record];
            });
          },
          onCompleted: (run) => {
            setAttempts(run.attempts);
            setSummary(run.final_summary);
            setFinalStatus(run.status);
            setMetrics({
              tokens: run.total_tokens,
              cost: run.total_cost_usd,
              durationMs: run.duration_ms,
            });
            onRunCompleted();
          },
          onError: (msg) => {
            setError(msg);
            setFinalStatus("failed");
          },
        },
        controller.signal,
      );
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        setError((err as Error).message || "Failed to execute run");
        setFinalStatus("failed");
      }
    } finally {
      setIsRunning(false);
    }
  };

  return (
    <div className="space-y-5">
      {/* Compact Hero Strip */}
      <div className="relative overflow-hidden rounded-2xl border border-zinc-800/90 bg-gradient-to-br from-zinc-900/95 via-zinc-900/80 to-emerald-950/30 p-5 shadow-2xl shadow-black/40 ring-1 ring-inset ring-white/[0.04]">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="inline-flex items-center gap-2 rounded-full border border-emerald-500/25 bg-emerald-500/10 px-2.5 py-0.5 text-[11px] font-medium text-emerald-300">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
              Ephemeral Sandbox + Self-Correcting Loop
            </div>
            <h2 className="font-display mt-2 text-xl font-bold tracking-tight text-white sm:text-2xl">
              Generate, Execute &amp; Self-Correct Code in Isolation
            </h2>
            <p className="mt-1 text-xs text-zinc-400 sm:text-sm">
              Watch LangGraph plan, write `pytest` suites, catch bugs from live tracebacks, and converge with side-by-side diffs.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <div className="rounded-xl border border-zinc-800 bg-zinc-950/70 px-3.5 py-2 text-right">
              <div className="text-[10px] font-medium uppercase tracking-wider text-zinc-500">
                Eval Recovery
              </div>
              <div className="font-mono text-sm font-bold text-emerald-400">
                71.9% → 100%
              </div>
            </div>
            <div className="rounded-xl border border-zinc-800 bg-zinc-950/70 px-3.5 py-2 text-right">
              <div className="text-[10px] font-medium uppercase tracking-wider text-zinc-500">
                CI Suite
              </div>
              <div className="font-mono text-sm font-bold text-cyan-300">
                43 Tests Passing
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Task Studio Card */}
      <form
        onSubmit={handleSubmit}
        className="rounded-2xl border border-zinc-800/90 bg-zinc-900/75 p-5 shadow-2xl shadow-black/40 backdrop-blur-md ring-1 ring-inset ring-white/[0.04]"
      >
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <label
            htmlFor="task-input"
            className="text-xs font-semibold uppercase tracking-wider text-zinc-300"
          >
            Prompt Studio
          </label>
          <div className="flex flex-wrap gap-1.5">
            {PRESET_TASKS.map((preset) => {
              const active = task === preset.prompt;
              return (
                <button
                  key={preset.label}
                  type="button"
                  onClick={() => setTask(preset.prompt)}
                  className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-[11px] font-medium transition ${
                    active
                      ? "border-emerald-500/50 bg-emerald-500/15 text-emerald-200 shadow-sm shadow-emerald-500/10"
                      : "border-zinc-800 bg-zinc-950/80 text-zinc-400 hover:border-zinc-700 hover:text-zinc-200"
                  }`}
                >
                  <span className={`h-1.5 w-1.5 rounded-full ${preset.dot}`} />
                  <span>{preset.label}</span>
                  <span className="hidden text-[10px] text-zinc-500 sm:inline">
                    · {preset.tag}
                  </span>
                </button>
              );
            })}
          </div>
        </div>

        <textarea
          id="task-input"
          rows={3}
          value={task}
          onChange={(e) => setTask(e.target.value)}
          placeholder="Describe the Python function or module to generate, test, and verify..."
          className="w-full rounded-xl border border-zinc-800 bg-zinc-950/90 p-3.5 text-sm text-zinc-100 placeholder-zinc-500 transition focus:border-emerald-500/70 focus:outline-none focus:ring-2 focus:ring-emerald-500/20"
        />

        <div className="mt-3.5 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="mr-1 inline-flex items-center gap-1 text-[11px] font-medium text-emerald-400">
              <svg className="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
              </svg>
              Sandbox:
            </span>
            {GUARDRAIL_BADGES.map((badge) => (
              <span
                key={badge}
                className="rounded-md border border-zinc-800 bg-zinc-950/90 px-2 py-0.5 font-mono text-[10px] text-zinc-400"
              >
                {badge}
              </span>
            ))}
          </div>

          <div className="flex items-center gap-3">
            <div className="flex items-center gap-2 text-xs text-zinc-300">
              <label htmlFor="retries-select">Max Retries:</label>
              <select
                id="retries-select"
                value={maxRetries}
                onChange={(e) => setMaxRetries(Number(e.target.value))}
                className="rounded-lg border border-zinc-800 bg-zinc-950 px-2.5 py-1.5 text-zinc-200 focus:border-emerald-500 focus:outline-none"
              >
                {[0, 1, 2, 3, 4, 5].map((n) => (
                  <option key={n} value={n}>
                    {n} {n === 0 ? "(single-shot)" : ""}
                  </option>
                ))}
              </select>
            </div>

            <button
              type="submit"
              disabled={isRunning || task.trim().length < 3}
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-emerald-400 via-teal-400 to-cyan-400 px-5 py-2 text-sm font-bold text-zinc-950 shadow-lg shadow-emerald-500/20 transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <svg className="h-4 w-4" viewBox="0 0 24 24" fill="currentColor">
                <path d="M8 5v14l11-7z" />
              </svg>
              {isRunning ? "Running Agent..." : "Run Agent"}
            </button>
          </div>
        </div>
      </form>

      {error && (
        <div className="rounded-xl border border-rose-500/40 bg-rose-950/40 p-3.5 text-sm text-rose-200">
          {error}
        </div>
      )}

      {/* KPI Metrics Row */}
      {(metrics || summary) && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="rounded-xl border border-zinc-800/90 border-l-2 border-l-emerald-400 bg-zinc-900/75 p-3.5">
            <div className="text-[11px] font-medium uppercase tracking-wider text-zinc-400">
              Status
            </div>
            <div
              className={`mt-1 font-display text-base font-bold uppercase ${
                finalStatus === "passed"
                  ? "text-emerald-400"
                  : finalStatus === "running"
                    ? "text-cyan-300"
                    : "text-rose-400"
              }`}
            >
              {finalStatus || "ready"}
            </div>
          </div>
          <div className="rounded-xl border border-zinc-800/90 border-l-2 border-l-cyan-400 bg-zinc-900/75 p-3.5">
            <div className="text-[11px] font-medium uppercase tracking-wider text-zinc-400">
              Attempts
            </div>
            <div className="mt-1 font-mono text-base font-bold text-white">
              {attempts.length}{" "}
              <span className="text-xs font-normal text-zinc-500">/ {maxRetries + 1}</span>
            </div>
          </div>
          <div className="rounded-xl border border-zinc-800/90 border-l-2 border-l-amber-400 bg-zinc-900/75 p-3.5">
            <div className="text-[11px] font-medium uppercase tracking-wider text-zinc-400">
              Tokens &amp; Cost
            </div>
            <div className="mt-1 font-mono text-base font-bold text-white">
              {(metrics?.tokens ?? 0).toLocaleString()}
              <span className="ml-1.5 text-xs font-normal text-zinc-400">
                (${(metrics?.cost ?? 0).toFixed(4)})
              </span>
            </div>
          </div>
          <div className="rounded-xl border border-zinc-800/90 border-l-2 border-l-teal-400 bg-zinc-900/75 p-3.5">
            <div className="text-[11px] font-medium uppercase tracking-wider text-zinc-400">
              Latency
            </div>
            <div className="mt-1 font-mono text-base font-bold text-white">
              {metrics?.durationMs ? `${metrics.durationMs.toFixed(0)} ms` : "—"}
            </div>
          </div>
        </div>
      )}

      {summary && (
        <div
          className={`flex flex-wrap items-center justify-between gap-2 rounded-xl border p-4 text-sm ${
            finalStatus === "passed"
              ? "border-emerald-500/35 bg-emerald-950/30 text-emerald-200"
              : "border-rose-500/35 bg-rose-950/30 text-rose-200"
          }`}
        >
          <span>{summary}</span>
          <span className="rounded-full border border-current/20 bg-zinc-950/70 px-3 py-0.5 font-mono text-xs font-semibold uppercase">
            {finalStatus}
          </span>
        </div>
      )}

      <LiveTimeline
        events={events}
        isRunning={isRunning}
        plan={plan}
        acceptanceCriteria={criteria}
      />

      <AttemptInspector attempts={attempts} />
      <CodeDiffViewer attempts={attempts} />
    </div>
  );
}
