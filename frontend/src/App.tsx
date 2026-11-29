import { useCallback, useEffect, useState } from "react";
import { fetchHealth, fetchRunDetail, fetchRuns } from "./api/client";
import { HistoryPage } from "./pages/HistoryPage";
import { WorkspacePage } from "./pages/WorkspacePage";
import type { HealthStatus, RunDetail, RunSummary } from "./types";

export function App() {
  const [page, setPage] = useState<"workspace" | "history">("workspace");
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [loadingRuns, setLoadingRuns] = useState(false);
  const [loadedRun, setLoadedRun] = useState<RunDetail | null>(null);

  const loadRuns = useCallback(async () => {
    setLoadingRuns(true);
    try {
      const list = await fetchRuns();
      setRuns(list);
    } catch {
      // API may not be running in standalone preview
    } finally {
      setLoadingRuns(false);
    }
  }, []);

  useEffect(() => {
    fetchHealth().then(setHealth).catch(() => setHealth(null));
    loadRuns();
  }, [loadRuns]);

  const handleSelectRun = async (runId: string) => {
    const detail = await fetchRunDetail(runId);
    setLoadedRun(detail);
    setPage("workspace");
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-950/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-3">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 font-mono text-sm font-bold text-white">
              SA
            </div>
            <div>
              <h1 className="text-base font-bold tracking-tight text-white">SandboxAgent</h1>
              <p className="text-xs text-slate-400">
                Autonomous Self-Correcting Docker Coding Agent
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {health && (
              <div className="hidden items-center gap-2 rounded-full border border-slate-800 bg-slate-900 px-3 py-1 text-xs text-slate-300 sm:flex">
                <span
                  className={`h-2 w-2 rounded-full ${
                    health.docker_available ? "bg-emerald-400" : "bg-amber-400"
                  }`}
                />
                <span>Docker: {health.docker_available ? "Ready" : "Unavailable"}</span>
                <span className="text-slate-600">|</span>
                <span className="font-mono">{health.llm_provider}</span>
              </div>
            )}

            <nav className="flex rounded-lg border border-slate-800 bg-slate-900 p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setPage("workspace")}
                className={`rounded-md px-3 py-1.5 font-medium transition ${
                  page === "workspace"
                    ? "bg-indigo-600 text-white"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                Workspace
              </button>
              <button
                type="button"
                onClick={() => {
                  setPage("history");
                  loadRuns();
                }}
                className={`rounded-md px-3 py-1.5 font-medium transition ${
                  page === "history"
                    ? "bg-indigo-600 text-white"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                History ({runs.length})
              </button>
            </nav>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-6">
        {page === "workspace" ? (
          <WorkspacePage loadedRun={loadedRun} onRunCompleted={loadRuns} />
        ) : (
          <HistoryPage
            runs={runs}
            loading={loadingRuns}
            onSelectRun={handleSelectRun}
            onRefresh={loadRuns}
          />
        )}
      </main>
    </div>
  );
}
export default App;
