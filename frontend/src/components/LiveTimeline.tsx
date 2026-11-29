import type { AgentNodeName, TimelineEvent } from "../types";

interface LiveTimelineProps {
  events: TimelineEvent[];
  isRunning: boolean;
  plan: string[];
  acceptanceCriteria: string[];
}

const PIPELINE_NODES: { key: AgentNodeName; label: string; desc: string }[] = [
  { key: "planner", label: "Planner", desc: "Steps & criteria" },
  { key: "coder", label: "Coder", desc: "Code + AST check" },
  { key: "executor", label: "Executor", desc: "Sandbox pytest" },
  { key: "critic", label: "Critic", desc: "Fix & loop detect" },
  { key: "finalizer", label: "Finalizer", desc: "Summary & history" },
];

const NODE_COLORS: Record<string, string> = {
  planner: "bg-sky-50 text-sky-700 border-sky-200",
  coder: "bg-slate-100 text-slate-800 border-slate-300",
  executor: "bg-amber-50 text-amber-800 border-amber-200",
  critic: "bg-rose-50 text-rose-700 border-rose-200",
  finalizer: "bg-emerald-50 text-emerald-700 border-emerald-200",
};

export function LiveTimeline({
  events,
  isRunning,
  plan,
  acceptanceCriteria,
}: LiveTimelineProps) {
  const visited = new Set(events.map((e) => e.node));
  const lastNode = events.length > 0 ? events[events.length - 1].node : null;
  const criticCount = events.filter((e) => e.node === "critic").length;

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-700">
            LangGraph Agent Workflow
          </h2>
          <p className="mt-0.5 text-xs text-slate-500">
            Real-time state transitions across Planner, Coder, Executor, Critic, and Finalizer
          </p>
        </div>
        <div className="flex items-center gap-2">
          {criticCount > 0 && (
            <span className="rounded-full border border-rose-200 bg-rose-50 px-2.5 py-0.5 text-xs font-medium text-rose-700">
              {criticCount} Self-Correction{criticCount > 1 ? "s" : ""}
            </span>
          )}
          {isRunning && (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-sky-200 bg-sky-50 px-3 py-0.5 text-xs font-medium text-sky-700">
              <span className="h-2 w-2 animate-pulse rounded-full bg-sky-500" />
              Streaming SSE
            </span>
          )}
        </div>
      </div>

      <div className="mb-4 grid grid-cols-2 gap-2 sm:grid-cols-5">
        {PIPELINE_NODES.map((node, index) => {
          const isVisited = visited.has(node.key);
          const isLatest = lastNode === node.key;
          return (
            <div
              key={node.key}
              className={`relative rounded-lg border px-3 py-2.5 transition ${
                isLatest && isRunning
                  ? "border-sky-500 bg-sky-50/70 ring-1 ring-sky-400"
                  : isVisited
                    ? "border-emerald-300 bg-emerald-50/60"
                    : "border-slate-200 bg-slate-50"
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="font-mono text-[11px] font-semibold uppercase text-slate-800">
                  {index + 1}. {node.label}
                </span>
                <span
                  className={`h-2 w-2 rounded-full ${
                    isLatest && isRunning
                      ? "animate-ping bg-sky-500"
                      : isVisited
                        ? "bg-emerald-500"
                        : "bg-slate-300"
                  }`}
                />
              </div>
              <div className="mt-0.5 text-[11px] text-slate-500">{node.desc}</div>
            </div>
          );
        })}
      </div>

      {events.length === 0 ? (
        <div className="rounded-lg border border-dashed border-slate-200 bg-slate-50 px-4 py-5 text-center text-xs text-slate-500">
          Pick a preset above or enter a coding prompt and click{" "}
          <strong className="text-slate-800">Run Agent</strong> to stream live execution events.
        </div>
      ) : (
        <ol className="space-y-2">
          {events.map((ev) => (
            <li
              key={ev.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50/70 px-3.5 py-2.5 text-xs"
            >
              <div className="flex items-center gap-2.5">
                <span
                  className={`rounded-md border px-2 py-0.5 font-mono text-[11px] font-semibold uppercase ${
                    NODE_COLORS[ev.node] ?? "border-slate-200 bg-slate-100 text-slate-700"
                  }`}
                >
                  {ev.node}
                </span>
                {ev.attempt > 0 && (
                  <span className="rounded bg-slate-200/70 px-2 py-0.5 font-mono text-[11px] text-slate-700">
                    Attempt #{ev.attempt}
                  </span>
                )}
                {ev.loopDetected && (
                  <span className="rounded border border-amber-200 bg-amber-50 px-2 py-0.5 font-medium text-amber-800">
                    Loop detected → Strategy shift
                  </span>
                )}
              </div>
              <div className="flex items-center gap-3 font-mono text-[11px] text-slate-500">
                <span>{ev.totalTokens.toLocaleString()} tok</span>
                <span>${ev.totalCostUsd.toFixed(4)}</span>
                <span className="text-slate-400">{ev.timestamp}</span>
              </div>
              {ev.criticInstruction && ev.node === "critic" && (
                <p className="mt-1 w-full rounded-md border border-rose-200 bg-rose-50 px-2.5 py-1.5 text-xs text-rose-800">
                  <strong className="text-rose-900">Fix:</strong> {ev.criticInstruction}
                </p>
              )}
            </li>
          ))}
        </ol>
      )}

      {(plan.length > 0 || acceptanceCriteria.length > 0) && (
        <div className="mt-4 grid gap-3 border-t border-slate-200 pt-4 md:grid-cols-2">
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
            <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-700">
              Execution Plan
            </h3>
            <ul className="list-inside list-disc space-y-1 text-xs text-slate-600">
              {plan.map((step, i) => (
                <li key={i}>{step}</li>
              ))}
            </ul>
          </div>
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
            <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-700">
              Acceptance Criteria
            </h3>
            <ul className="list-inside list-disc space-y-1 text-xs text-slate-600">
              {acceptanceCriteria.map((crit, i) => (
                <li key={i}>{crit}</li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}
