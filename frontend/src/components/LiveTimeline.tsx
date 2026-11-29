import type { TimelineEvent } from "../types";

interface LiveTimelineProps {
  events: TimelineEvent[];
  isRunning: boolean;
  plan: string[];
  acceptanceCriteria: string[];
}

const NODE_COLORS: Record<string, string> = {
  planner: "bg-sky-500/20 text-sky-300 border-sky-500/40",
  coder: "bg-indigo-500/20 text-indigo-300 border-indigo-500/40",
  executor: "bg-amber-500/20 text-amber-300 border-amber-500/40",
  critic: "bg-rose-500/20 text-rose-300 border-rose-500/40",
  finalizer: "bg-emerald-500/20 text-emerald-300 border-emerald-500/40",
};

export function LiveTimeline({
  events,
  isRunning,
  plan,
  acceptanceCriteria,
}: LiveTimelineProps) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
          Agent Execution Timeline
        </h2>
        {isRunning && (
          <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-500/20 px-2.5 py-0.5 text-xs font-medium text-indigo-300">
            <span className="h-2 w-2 animate-pulse rounded-full bg-indigo-400" />
            Streaming
          </span>
        )}
      </div>

      {events.length === 0 ? (
        <p className="text-sm text-slate-500">
          Submit a coding task to observe Planner, Coder, Executor, and Critic steps in real time.
        </p>
      ) : (
        <ol className="space-y-2.5">
          {events.map((ev) => (
            <li
              key={ev.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800/80 bg-slate-950/60 px-3 py-2 text-xs"
            >
              <div className="flex items-center gap-2.5">
                <span
                  className={`rounded-md border px-2 py-0.5 font-mono font-semibold uppercase ${
                    NODE_COLORS[ev.node] ?? "bg-slate-800 text-slate-200 border-slate-700"
                  }`}
                >
                  {ev.node}
                </span>
                {ev.attempt > 0 && (
                  <span className="text-slate-400">Attempt #{ev.attempt}</span>
                )}
                {ev.loopDetected && (
                  <span className="rounded bg-amber-500/20 px-1.5 py-0.5 font-medium text-amber-300">
                    Loop detected → Strategy shift
                  </span>
                )}
              </div>
              <div className="flex items-center gap-3 text-slate-400">
                <span>{ev.totalTokens.toLocaleString()} tok</span>
                <span>${ev.totalCostUsd.toFixed(4)}</span>
                <span className="text-slate-500">{ev.timestamp}</span>
              </div>
              {ev.criticInstruction && ev.node === "critic" && (
                <p className="mt-1 w-full text-xs text-rose-200/90">
                  Fix instruction: {ev.criticInstruction}
                </p>
              )}
            </li>
          ))}
        </ol>
      )}

      {(plan.length > 0 || acceptanceCriteria.length > 0) && (
        <div className="mt-4 grid gap-3 border-t border-slate-800 pt-3 md:grid-cols-2">
          <div>
            <h3 className="mb-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
              Plan
            </h3>
            <ul className="list-inside list-disc space-y-1 text-xs text-slate-300">
              {plan.map((step, i) => (
                <li key={i}>{step}</li>
              ))}
            </ul>
          </div>
          <div>
            <h3 className="mb-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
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
