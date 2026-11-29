import type { RunSummary } from "../types";

interface HistoryPageProps {
  runs: RunSummary[];
  loading: boolean;
  onSelectRun: (runId: string) => void;
  onRefresh: () => void;
}

export function HistoryPage({ runs, loading, onSelectRun, onRefresh }: HistoryPageProps) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-700">
          Past Runs
        </h2>
        <button
          type="button"
          onClick={onRefresh}
          className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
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
              <tr className="border-b border-slate-200 text-slate-500">
                <th className="py-2.5 pr-3">Status</th>
                <th className="py-2.5 pr-3">Task</th>
                <th className="py-2.5 pr-3">Attempts</th>
                <th className="py-2.5 pr-3">Provider</th>
                <th className="py-2.5 pr-3">Tokens</th>
                <th className="py-2.5 pr-3">Latency</th>
                <th className="py-2.5 text-right">Inspect</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {runs.map((run) => (
                <tr key={run.id} className="hover:bg-slate-50">
                  <td className="py-3 pr-3">
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-[10px] font-semibold uppercase ${
                        run.passed
                          ? "border border-emerald-200 bg-emerald-50 text-emerald-700"
                          : "border border-rose-200 bg-rose-50 text-rose-700"
                      }`}
                    >
                      {run.status}
                    </span>
                  </td>
                  <td className="max-w-md truncate py-3 pr-3 font-medium text-slate-800" title={run.task}>
                    {run.task}
                  </td>
                  <td className="py-3 pr-3 font-mono text-slate-600">{run.total_attempts}</td>
                  <td className="py-3 pr-3 font-mono text-slate-500">{run.provider}</td>
                  <td className="py-3 pr-3 font-mono text-slate-600">
                    {run.total_tokens.toLocaleString()}
                  </td>
                  <td className="py-3 pr-3 font-mono text-slate-500">{run.duration_ms.toFixed(0)} ms</td>
                  <td className="py-3 text-right">
                    <button
                      type="button"
                      onClick={() => onSelectRun(run.id)}
                      className="rounded-md border border-slate-200 bg-white px-2.5 py-1 font-medium text-slate-700 hover:border-slate-900 hover:bg-slate-900 hover:text-white"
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
