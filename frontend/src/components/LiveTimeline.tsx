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
  planner: "border-cyan-500/40 bg-cyan-500/15 text-cyan-300",
  coder: "border-teal-500/40 bg-teal-500/15 text-teal-300",
  executor: "border-amber-500/40 bg-amber-500/15 text-amber-300",
  critic: "border-rose-500/40 bg-rose-500/15 text-rose-300",
  finalizer: "border-emerald-500/40 bg-emerald-500/15 text-emerald-300",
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
    <div className="rounded-2xl border border-zinc-800/90 bg-zinc-900/75 p-5 shadow-2xl shadow-black/40 backdrop-blur-md ring-1 ring-inset ring-white/[0.04]">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="font-display text-xs font-semibold uppercase tracking-wider text-zinc-200">
            LangGraph Execution Pipeline
          </h2>
          <p className="mt-0.5 text-xs text-zinc-400">
            Real-time state transitions across Planner, Coder, Executor, Critic, and Finalizer
          </p>
        </div>
        <div className="flex items-center gap-2">
          {criticCount > 0 && (
            <span className="rounded-full border border-rose-500/35 bg-rose-500/10 px-2.5 py-0.5 text-xs font-medium text-rose-300">
              {criticCount} Self-Correction{criticCount > 1 ? "s" : ""}
            </span>
          )}
          {isRunning && (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-cyan-500/35 bg-cyan-500/15 px-3 py-0.5 text-xs font-medium text-cyan-300">
              <span className="h-2 w-2 animate-pulse rounded-full bg-cyan-400" />
              Streaming SSE
            </span>
          )}
        </div>
      </div>

      <div className="mb-4 grid grid-cols-2 gap-2.5 sm:grid-cols-5">
        {PIPELINE_NODES.map((node, index) => {
          const isVisited = visited.has(node.key);
          const isLatest = lastNode === node.key;
          return (
            <div
              key={node.key}
              className={`relative rounded-xl border px-3.5 py-3 transition ${
                isLatest && isRunning
                  ? "border-cyan-400/70 bg-cyan-500/15 ring-1 ring-cyan-400/40"
                  : isVisited
                    ? node.key === "critic"
                      ? "border-rose-500/40 bg-rose-500/10"
                      : "border-emerald-500/40 bg-emerald-500/10"
                    : "border-zinc-800 bg-zinc-950/70"
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="font-mono text-[11px] font-semibold uppercase text-zinc-100">
                  {index + 1}. {node.label}
                </span>
                <span
                  className={`h-2 w-2 rounded-full ${
                    isLatest && isRunning
                      ? "animate-ping bg-cyan-400"
                      : isVisited
                        ? node.key === "critic"
                          ? "bg-rose-400"
                          : "bg-emerald-400 shadow-[0_0_8px_rgba(16,185,129,0.7)]"
                        : "bg-zinc-700"
                  }`}
                />
              </div>
              <div className="mt-1 text-[11px] text-zinc-400">{node.desc}</div>
            </div>
          );
        })}
      </div>

      {events.length === 0 ? (
        <div className="rounded-xl border border-dashed border-zinc-800 bg-zinc-950/50 px-4 py-6 text-center text-xs text-zinc-500">
          Pick a preset above or enter a coding prompt and click{" "}
          <strong className="text-emerald-300">Run Agent</strong> to watch live node execution.
        </div>
      ) : (
        <ol className="space-y-2">
          {events.map((ev) => (
            <li
              key={ev.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-zinc-800/80 bg-zinc-950/80 px-3.5 py-2.5 text-xs"
            >
              <div className="flex items-center gap-2.5">
                <span
                  className={`rounded-md border px-2 py-0.5 font-mono text-[11px] font-semibold uppercase ${
                    NODE_COLORS[ev.node] ?? "border-zinc-700 bg-zinc-800 text-zinc-200"
                  }`}
                >
                  {ev.node}
                </span>
                {ev.attempt > 0 && (
                  <span className="rounded bg-zinc-800 px-2 py-0.5 font-mono text-[11px] text-zinc-300">
                    Attempt #{ev.attempt}
                  </span>
                )}
                {ev.loopDetected && (
                  <span className="rounded border border-amber-500/30 bg-amber-500/15 px-2 py-0.5 font-medium text-amber-300">
                    Loop detected → Strategy shift
                  </span>
                )}
              </div>
              <div className="flex items-center gap-3 font-mono text-[11px] text-zinc-400">
                <span>{ev.totalTokens.toLocaleString()} tok</span>
                <span>${ev.totalCostUsd.toFixed(4)}</span>
                <span className="text-zinc-500">{ev.timestamp}</span>
              </div>
              {ev.criticInstruction && ev.node === "critic" && (
                <p className="mt-1 w-full rounded-lg border border-rose-500/25 bg-rose-950/30 px-2.5 py-1.5 text-xs text-rose-200">
                  <strong className="text-rose-300">Fix:</strong> {ev.criticInstruction}
                </p>
              )}
            </li>
          ))}
        </ol>
      )}

      {(plan.length > 0 || acceptanceCriteria.length > 0) && (
        <div className="mt-4 grid gap-3 border-t border-zinc-800/80 pt-4 md:grid-cols-2">
          <div className="rounded-xl border border-zinc-800/80 bg-zinc-950/60 p-3.5">
            <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-cyan-300">
              Execution Plan
            </h3>
            <ul className="list-inside list-disc space-y-1 text-xs text-zinc-300">
              {plan.map((step, i) => (
                <li key={i}>{step}</li>
              ))}
            </ul>
          </div>
          <div className="rounded-xl border border-zinc-800/80 bg-zinc-950/60 p-3.5">
            <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-emerald-300">
              Acceptance Criteria
            </h3>
            <ul className="list-inside list-disc space-y-1 text-xs text-zinc-300">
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
