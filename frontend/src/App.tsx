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
        className="inline-flex items-center gap-1.5 text-emerald-300"
      >
        <span className="h-2 w-2 rounded-full bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.8)]" />
        Sandbox: Docker
      </span>
    );
  }
  if (backend === "isolated_subprocess") {
    return (
      <span
        title="Running isolated pytest subprocesses on cloud PaaS (full Docker container isolation active in Docker Compose & CI)"
        className="inline-flex items-center gap-1.5 text-cyan-300"
      >
        <span className="h-2 w-2 rounded-full bg-cyan-400 shadow-[0_0_8px_rgba(34,211,238,0.8)]" />
        Sandbox: Isolated Runner
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 text-amber-300">
      <span className="h-2 w-2 rounded-full bg-amber-400" />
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
    <div className="min-h-screen bg-slate-950 text-slate-100 selection:bg-indigo-500/30">
      <div className="pointer-events-none fixed inset-x-0 top-0 h-80 bg-[radial-gradient(ellipse_at_top,_rgba(79,70,229,0.18),_rgba(15,23,42,0)_70%)]" />

      <header className="sticky top-0 z-20 border-b border-slate-800/80 bg-slate-950/85 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-cyan-500 font-mono text-sm font-bold text-white shadow-lg shadow-indigo-500/25">
              SA
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-base font-bold tracking-tight text-white">SandboxAgent</h1>
                <span className="rounded-full border border-indigo-500/30 bg-indigo-500/10 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-indigo-300">
                  LangGraph
                </span>
              </div>
              <p className="text-xs text-slate-400">
                Autonomous Self-Correcting Coding &amp; Verification Sandbox
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {health && (
              <div className="hidden items-center gap-2.5 rounded-full border border-slate-800 bg-slate-900/90 px-3.5 py-1.5 text-xs sm:flex">
                {renderSandboxPill(health)}
                <span className="text-slate-700">|</span>
                <span className="font-mono text-slate-300">
                  {health.llm_provider === "fake" ? "FakeLLM (Demo)" : health.llm_provider}
                </span>
              </div>
            )}

            <nav className="flex rounded-xl border border-slate-800 bg-slate-900/90 p-1 text-xs">
              <button
                type="button"
                onClick={() => setPage("workspace")}
                className={`rounded-lg px-3.5 py-1.5 font-medium transition ${
                  page === "workspace"
                    ? "bg-indigo-600 text-white shadow-sm shadow-indigo-500/30"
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
                className={`rounded-lg px-3.5 py-1.5 font-medium transition ${
                  page === "history"
                    ? "bg-indigo-600 text-white shadow-sm shadow-indigo-500/30"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                History ({runs.length})
              </button>
            </nav>
          </div>
        </div>
      </header>

      <main className="relative mx-auto max-w-6xl px-4 py-6">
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
