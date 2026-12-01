import type { RunSummary } from "../types";

interface HistoryPageProps {
  runs: RunSummary[];
  loading: boolean;
  onSelectRun: (runId: string) => void;
  onRefresh: () => void;
}

export function HistoryPage({ runs, loading, onSelectRun, onRefresh }: HistoryPageProps) {
  return (
    <div className="rounded-2xl border border-zinc-800/90 bg-zinc-900/75 p-5 shadow-2xl shadow-black/40 backdrop-blur-md ring-1 ring-inset ring-white/[0.04]">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h2 className="font-display text-xs font-semibold uppercase tracking-wider text-zinc-200">
            Execution History
          </h2>
          <p className="mt-0.5 text-xs text-zinc-400">
            Inspect persisted runs, attempt diffs, and critic notes
          </p>
        </div>
        <button
          type="button"
          onClick={onRefresh}
          className="rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-1.5 text-xs font-medium text-zinc-300 transition hover:border-emerald-500/50 hover:text-emerald-300"
        >
          {loading ? "Refreshing..." : "Refresh"}
        </button>
      </div>

      {runs.length === 0 ? (
        <p className="text-sm text-zinc-500">No recorded runs yet.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-zinc-800 text-zinc-400">
                <th className="py-2.5 pr-3">Status</th>
                <th className="py-2.5 pr-3">Task</th>
                <th className="py-2.5 pr-3">Attempts</th>
                <th className="py-2.5 pr-3">Provider</th>
                <th className="py-2.5 pr-3">Tokens</th>
                <th className="py-2.5 pr-3">Latency</th>
                <th className="py-2.5 text-right">Inspect</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-800/60">
              {runs.map((run) => (
                <tr key={run.id} className="transition hover:bg-zinc-950/60">
                  <td className="py-3 pr-3">
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-[10px] font-semibold uppercase ${
                        run.passed
                          ? "border border-emerald-500/30 bg-emerald-500/15 text-emerald-300"
                          : "border border-rose-500/30 bg-rose-500/15 text-rose-300"
                      }`}
                    >
                      {run.status}
                    </span>
                  </td>
                  <td className="max-w-md truncate py-3 pr-3 font-medium text-zinc-200" title={run.task}>
                    {run.task}
                  </td>
                  <td className="py-3 pr-3 font-mono text-zinc-300">{run.total_attempts}</td>
                  <td className="py-3 pr-3 font-mono text-zinc-400">{run.provider}</td>
                  <td className="py-3 pr-3 font-mono text-zinc-300">
                    {run.total_tokens.toLocaleString()}
                  </td>
                  <td className="py-3 pr-3 font-mono text-zinc-400">{run.duration_ms.toFixed(0)} ms</td>
                  <td className="py-3 text-right">
                    <button
                      type="button"
                      onClick={() => onSelectRun(run.id)}
                      className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-2.5 py-1 font-medium text-emerald-300 transition hover:bg-emerald-500 hover:text-zinc-950"
                    >
                      Open
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
