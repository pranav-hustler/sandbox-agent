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
  planner: "bg-sky-500/15 text-sky-300 border-sky-500/40",
  coder: "bg-indigo-500/15 text-indigo-300 border-indigo-500/40",
  executor: "bg-amber-500/15 text-amber-300 border-amber-500/40",
  critic: "bg-rose-500/15 text-rose-300 border-rose-500/40",
  finalizer: "bg-emerald-500/15 text-emerald-300 border-emerald-500/40",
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
    <div className="rounded-2xl border border-slate-800/90 bg-slate-900/60 p-5 shadow-xl shadow-black/20">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-300">
            LangGraph Agent Workflow
          </h2>
          <p className="mt-0.5 text-xs text-slate-500">
            Real-time state transitions across Planner, Coder, Executor, Critic, and Finalizer
          </p>
        </div>
        <div className="flex items-center gap-2">
          {criticCount > 0 && (
            <span className="rounded-full border border-rose-500/30 bg-rose-500/10 px-2.5 py-0.5 text-xs font-medium text-rose-300">
              {criticCount} Self-Correction{criticCount > 1 ? "s" : ""}
            </span>
          )}
          {isRunning && (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-indigo-500/30 bg-indigo-500/15 px-3 py-0.5 text-xs font-medium text-indigo-300">
              <span className="h-2 w-2 animate-pulse rounded-full bg-indigo-400" />
              Streaming SSE
            </span>
          )}
        </div>
      </div>

      {/* Connected 5-Node Pipeline Bar */}
      <div className="mb-4 grid grid-cols-2 gap-2 sm:grid-cols-5">
        {PIPELINE_NODES.map((node, index) => {
          const isVisited = visited.has(node.key);
          const isLatest = lastNode === node.key;
          return (
            <div
              key={node.key}
              className={`relative rounded-xl border px-3 py-2.5 transition ${
                isLatest && isRunning
                  ? "border-indigo-400 bg-indigo-500/15 ring-1 ring-indigo-400/40"
                  : isVisited
                    ? "border-emerald-500/35 bg-emerald-500/10"
                    : "border-slate-800 bg-slate-950/60"
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="font-mono text-[11px] font-semibold uppercase text-slate-200">
                  {index + 1}. {node.label}
                </span>
                <span
                  className={`h-2 w-2 rounded-full ${
                    isLatest && isRunning
                      ? "animate-ping bg-indigo-400"
                      : isVisited
                        ? "bg-emerald-400"
                        : "bg-slate-700"
                  }`}
                />
              </div>
              <div className="mt-0.5 text-[11px] text-slate-400">{node.desc}</div>
            </div>
          );
        })}
      </div>

      {events.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-800 bg-slate-950/40 px-4 py-5 text-center text-xs text-slate-500">
          Pick a preset above or enter a coding prompt and click <strong className="text-slate-300">Run Agent</strong> to stream live execution events.
        </div>
      ) : (
        <ol className="space-y-2">
          {events.map((ev) => (
            <li
              key={ev.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-800/80 bg-slate-950/70 px-3.5 py-2.5 text-xs"
            >
              <div className="flex items-center gap-2.5">
                <span
                  className={`rounded-md border px-2 py-0.5 font-mono text-[11px] font-semibold uppercase ${
                    NODE_COLORS[ev.node] ?? "bg-slate-800 text-slate-200 border-slate-700"
                  }`}
                >
                  {ev.node}
                </span>
                {ev.attempt > 0 && (
                  <span className="rounded bg-slate-800/80 px-2 py-0.5 font-mono text-[11px] text-slate-300">
                    Attempt #{ev.attempt}
                  </span>
                )}
                {ev.loopDetected && (
                  <span className="rounded bg-amber-500/20 px-2 py-0.5 font-medium text-amber-300">
                    Loop detected → Strategy shift
                  </span>
                )}
              </div>
              <div className="flex items-center gap-3 font-mono text-[11px] text-slate-400">
                <span>{ev.totalTokens.toLocaleString()} tok</span>
                <span>${ev.totalCostUsd.toFixed(4)}</span>
                <span className="text-slate-500">{ev.timestamp}</span>
              </div>
              {ev.criticInstruction && ev.node === "critic" && (
                <p className="mt-1 w-full rounded-lg border border-rose-500/20 bg-rose-950/25 px-2.5 py-1.5 text-xs text-rose-200/90">
                  <strong className="text-rose-300">Fix:</strong> {ev.criticInstruction}
                </p>
              )}
            </li>
          ))}
        </ol>
      )}

      {(plan.length > 0 || acceptanceCriteria.length > 0) && (
        <div className="mt-4 grid gap-3 border-t border-slate-800/80 pt-4 md:grid-cols-2">
          <div className="rounded-xl border border-slate-800/70 bg-slate-950/50 p-3">
            <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-sky-300">
              Execution Plan
            </h3>
            <ul className="list-inside list-disc space-y-1 text-xs text-slate-300">
              {plan.map((step, i) => (
                <li key={i}>{step}</li>
              ))}
            </ul>
          </div>
          <div className="rounded-xl border border-slate-800/70 bg-slate-950/50 p-3">
            <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-emerald-300">
              Acceptance Criteria
            </h3>
            <ul className="list-inside list-disc space-y-1 text-xs text-slate-300">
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
