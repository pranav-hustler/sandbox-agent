import { useCallback, useEffect, useState } from "react";
import { fetchHealth, fetchRunDetail, fetchRuns } from "./api/client";
import { HistoryPage } from "./pages/HistoryPage";
import { WorkspacePage } from "./pages/WorkspacePage";
import type { HealthStatus, RunDetail, RunSummary } from "./types";

function renderSandboxPill(health: HealthStatus) {
  const backend =
    health.execution_backend ??
    (health.docker_available ? "docker_sandbox" : "unavailable");

  if (backend === "docker_sandbox") {
    return (
      <span
        title="Ephemeral Docker containers with no network, 256MB RAM, read-only rootfs"
        className="inline-flex items-center gap-1.5 font-medium text-emerald-700"
      >
        <span className="h-2 w-2 rounded-full bg-emerald-500" />
        Sandbox: Docker
      </span>
    );
  }
  if (backend === "isolated_subprocess") {
    return (
      <span
        title="Running isolated pytest subprocesses on cloud PaaS (full Docker container isolation active in Docker Compose & CI)"
        className="inline-flex items-center gap-1.5 font-medium text-teal-700"
      >
        <span className="h-2 w-2 rounded-full bg-teal-500" />
        Sandbox: Isolated Runner
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 font-medium text-amber-700">
      <span className="h-2 w-2 rounded-full bg-amber-500" />
      Sandbox: Unavailable
    </span>
  );
}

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
    <div className="min-h-screen bg-slate-50 text-slate-900 selection:bg-slate-900 selection:text-white">
      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur-sm">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-900 font-mono text-sm font-bold text-white">
              SA
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-base font-bold tracking-tight text-slate-900">
                  SandboxAgent
                </h1>
                <span className="rounded-md border border-slate-200 bg-slate-100 px-2 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-slate-600">
                  LangGraph
                </span>
              </div>
              <p className="text-xs text-slate-500">
                Autonomous Self-Correcting Coding &amp; Verification Sandbox
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {health && (
              <div className="hidden items-center gap-2.5 rounded-full border border-slate-200 bg-slate-50 px-3.5 py-1.5 text-xs sm:flex">
                {renderSandboxPill(health)}
                <span className="text-slate-300">|</span>
                <span className="font-mono text-slate-600">
                  {health.llm_provider === "fake" ? "FakeLLM (Demo)" : health.llm_provider}
                </span>
              </div>
            )}

            <nav className="flex rounded-lg border border-slate-200 bg-slate-100 p-1 text-xs">
              <button
                type="button"
                onClick={() => setPage("workspace")}
                className={`rounded-md px-3.5 py-1.5 font-medium transition ${
                  page === "workspace"
                    ? "bg-white text-slate-900 shadow-sm"
                    : "text-slate-600 hover:text-slate-900"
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
                className={`rounded-md px-3.5 py-1.5 font-medium transition ${
                  page === "history"
                    ? "bg-white text-slate-900 shadow-sm"
                    : "text-slate-600 hover:text-slate-900"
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
