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
    label: "CSV Top Sales (Self-Correction)",
    prompt:
      "Write a function top_sales(csv_text) that parses a CSV and returns the top 5 rows by sales.",
  },
  {
    label: "Balanced Brackets",
    prompt:
      "Write is_balanced(s: str) -> bool checking balanced ()[]{} brackets while ignoring non-bracket characters.",
  },
  {
    label: "Merge Intervals",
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
      {/* Task Input Card */}
      <form
        onSubmit={handleSubmit}
        className="rounded-2xl border border-slate-800/90 bg-slate-900/60 p-5 shadow-xl shadow-black/20"
      >
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <label
            htmlFor="task-input"
            className="text-xs font-semibold uppercase tracking-wider text-slate-300"
          >
            Natural-Language Coding Task
          </label>
          <div className="flex flex-wrap gap-1.5">
            {PRESET_TASKS.map((preset) => (
              <button
                key={preset.label}
                type="button"
                onClick={() => setTask(preset.prompt)}
                className={`rounded-lg border px-2.5 py-1 text-[11px] font-medium transition ${
                  task === preset.prompt
                    ? "border-indigo-500/60 bg-indigo-500/15 text-indigo-200"
                    : "border-slate-800 bg-slate-950/80 text-slate-400 hover:border-slate-700 hover:text-slate-200"
                }`}
              >
                {preset.label}
              </button>
            ))}
          </div>
        </div>

        <textarea
          id="task-input"
          rows={3}
          value={task}
          onChange={(e) => setTask(e.target.value)}
          placeholder="Describe the Python function or module to generate, test, and verify..."
          className="w-full rounded-xl border border-slate-700/80 bg-slate-950/90 p-3.5 text-sm text-slate-100 placeholder-slate-500 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500/40"
        />

        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-1.5">
            {GUARDRAIL_BADGES.map((badge) => (
              <span
                key={badge}
                className="rounded-md border border-slate-800 bg-slate-950/80 px-2 py-0.5 font-mono text-[10px] text-slate-400"
              >
                {badge}
              </span>
            ))}
          </div>

          <div className="flex items-center gap-3">
            <div className="flex items-center gap-2 text-xs text-slate-300">
              <label htmlFor="retries-select">Max Retries:</label>
              <select
                id="retries-select"
                value={maxRetries}
                onChange={(e) => setMaxRetries(Number(e.target.value))}
                className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-slate-200"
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
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-indigo-600 to-indigo-500 px-5 py-2 text-sm font-semibold text-white shadow-lg shadow-indigo-500/25 transition hover:from-indigo-500 hover:to-indigo-400 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {isRunning ? "Running..." : "Run Agent"}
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
          <div className="rounded-xl border border-slate-800/90 bg-slate-900/60 p-3.5">
            <div className="text-[11px] uppercase tracking-wider text-slate-400">Status</div>
            <div
              className={`mt-1 text-base font-bold uppercase ${
                finalStatus === "passed"
                  ? "text-emerald-400"
                  : finalStatus === "running"
                    ? "text-indigo-300"
                    : "text-rose-400"
              }`}
            >
              {finalStatus || "ready"}
            </div>
          </div>
          <div className="rounded-xl border border-slate-800/90 bg-slate-900/60 p-3.5">
            <div className="text-[11px] uppercase tracking-wider text-slate-400">Attempts</div>
            <div className="mt-1 font-mono text-base font-bold text-white">
              {attempts.length} <span className="text-xs font-normal text-slate-500">/ {maxRetries + 1}</span>
            </div>
          </div>
          <div className="rounded-xl border border-slate-800/90 bg-slate-900/60 p-3.5">
            <div className="text-[11px] uppercase tracking-wider text-slate-400">Tokens &amp; Cost</div>
            <div className="mt-1 font-mono text-base font-bold text-white">
              {(metrics?.tokens ?? 0).toLocaleString()}
              <span className="ml-1.5 text-xs font-normal text-slate-400">
                (${(metrics?.cost ?? 0).toFixed(4)})
              </span>
            </div>
          </div>
          <div className="rounded-xl border border-slate-800/90 bg-slate-900/60 p-3.5">
            <div className="text-[11px] uppercase tracking-wider text-slate-400">Latency</div>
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
              ? "border-emerald-500/40 bg-emerald-950/25 text-emerald-200"
              : "border-rose-500/40 bg-rose-950/25 text-rose-200"
          }`}
        >
          <span>{summary}</span>
          <span className="rounded-full bg-slate-950/80 px-3 py-0.5 font-mono text-xs font-semibold uppercase">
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
