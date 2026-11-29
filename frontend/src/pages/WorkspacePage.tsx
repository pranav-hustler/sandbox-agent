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

export function WorkspacePage({ loadedRun, onRunCompleted }: WorkspacePageProps) {
  const [task, setTask] = useState(
    "Write a function top_sales(csv_text) that parses a CSV and returns the top 5 rows by sales.",
  );
  const [maxRetries, setMaxRetries] = useState(4);
  const [isRunning, setIsRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [events, setEvents] = useState<TimelineEvent[]>([]);
  const [plan, setPlan] = useState<string[]>([]);
  const [criteria, setCriteria] = useState<string[]>([]);
  const [attempts, setAttempts] = useState<AttemptRecord[]>([]);
  const [summary, setSummary] = useState<string>("");
  const [finalStatus, setFinalStatus] = useState<string>("");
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
      <form
        onSubmit={handleSubmit}
        className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 shadow-lg"
      >
        <label htmlFor="task-input" className="mb-2 block text-xs font-semibold uppercase tracking-wider text-slate-400">
          Natural-Language Coding Task
        </label>
        <textarea
          id="task-input"
          rows={3}
          value={task}
          onChange={(e) => setTask(e.target.value)}
          placeholder="Describe the Python function or module to build and test..."
          className="w-full rounded-lg border border-slate-700 bg-slate-950 p-3 text-sm text-slate-100 placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
        />

        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-xs text-slate-300">
            <label htmlFor="retries-select">Max Retries:</label>
            <select
              id="retries-select"
              value={maxRetries}
              onChange={(e) => setMaxRetries(Number(e.target.value))}
              className="rounded border border-slate-700 bg-slate-950 px-2 py-1 text-slate-200"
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
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isRunning ? "Running in Sandbox..." : "Run"}
          </button>
        </div>
      </form>

      {error && (
        <div className="rounded-xl border border-rose-500/40 bg-rose-950/40 p-3 text-sm text-rose-200">
          {error}
        </div>
      )}

      {summary && (
        <div
          className={`flex flex-wrap items-center justify-between gap-2 rounded-xl border p-4 text-sm ${
            finalStatus === "passed"
              ? "border-emerald-500/40 bg-emerald-950/30 text-emerald-200"
              : "border-rose-500/40 bg-rose-950/30 text-rose-200"
          }`}
        >
          <span>{summary}</span>
          <span className="rounded-full bg-slate-950/70 px-3 py-0.5 text-xs font-semibold uppercase">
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
