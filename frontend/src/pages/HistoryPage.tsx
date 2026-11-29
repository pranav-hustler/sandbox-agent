import type { RunSummary } from "../types";

interface HistoryPageProps {
  runs: RunSummary[];
  loading: boolean;
  onSelectRun: (runId: string) => void;
  onRefresh: () => void;
}

export function HistoryPage({ runs, loading, onSelectRun, onRefresh }: HistoryPageProps) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
          Past Runs
        </h2>
        <button
          type="button"
          onClick={onRefresh}
          className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1 text-xs font-medium text-slate-200 hover:border-slate-500"
        >
          {loading ? "Refreshing..." : "Refresh"}
        </button>
      </div>

      {runs.length === 0 ? (
        <p className="text-sm text-slate-500">No recorded runs yet.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 text-slate-400">
                <th className="py-2 pr-3">Status</th>
                <th className="py-2 pr-3">Task</th>
                <th className="py-2 pr-3">Attempts</th>
                <th className="py-2 pr-3">Provider</th>
                <th className="py-2 pr-3">Tokens</th>
                <th className="py-2 pr-3">Latency</th>
                <th className="py-2 text-right">Inspect</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {runs.map((run) => (
                <tr key={run.id} className="hover:bg-slate-950/50">
                  <td className="py-2.5 pr-3">
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase ${
                        run.passed
                          ? "bg-emerald-500/20 text-emerald-300"
                          : "bg-rose-500/20 text-rose-300"
                      }`}
                    >
                      {run.status}
                    </span>
                  </td>
                  <td className="max-w-md truncate py-2.5 pr-3 text-slate-200" title={run.task}>
                    {run.task}
                  </td>
                  <td className="py-2.5 pr-3 text-slate-300">{run.total_attempts}</td>
                  <td className="py-2.5 pr-3 font-mono text-slate-400">{run.provider}</td>
                  <td className="py-2.5 pr-3 text-slate-300">
                    {run.total_tokens.toLocaleString()}
                  </td>
                  <td className="py-2.5 pr-3 text-slate-400">{run.duration_ms.toFixed(0)} ms</td>
                  <td className="py-2.5 text-right">
                    <button
                      type="button"
                      onClick={() => onSelectRun(run.id)}
                      className="rounded border border-indigo-500/50 bg-indigo-500/10 px-2.5 py-1 font-medium text-indigo-300 hover:bg-indigo-500/20"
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
