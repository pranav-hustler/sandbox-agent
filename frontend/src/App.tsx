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
        className="inline-flex items-center gap-1.5 font-medium text-emerald-300"
      >
        <span className="h-2 w-2 rounded-full bg-emerald-400 shadow-[0_0_10px_rgba(16,185,129,0.9)]" />
        Docker Sandbox
      </span>
    );
  }
  if (backend === "isolated_subprocess") {
    return (
      <span
        title="Running isolated pytest subprocesses on cloud PaaS (full Docker container isolation active in Docker Compose & CI)"
        className="inline-flex items-center gap-1.5 font-medium text-cyan-300"
      >
        <span className="h-2 w-2 rounded-full bg-cyan-400 shadow-[0_0_10px_rgba(34,211,238,0.9)]" />
        Isolated Runner
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 font-medium text-amber-300">
      <span className="h-2 w-2 rounded-full bg-amber-400" />
      Sandbox Unavailable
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
    <div className="relative min-h-screen bg-[#09090B] text-zinc-100 selection:bg-emerald-500/30 selection:text-emerald-200">
      {/* Ambient studio lighting + dot grid */}
      <div className="bg-dot-grid pointer-events-none fixed inset-0 opacity-70" />
      <div className="pointer-events-none fixed inset-x-0 top-0 h-[420px] bg-[radial-gradient(ellipse_70%_50%_at_50%_-10%,rgba(16,185,129,0.16),rgba(6,182,212,0.08)_45%,transparent_80%)]" />

      <header className="sticky top-0 z-30 border-b border-zinc-800/80 bg-[#09090B]/80 backdrop-blur-xl">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-3">
            <div className="relative flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-emerald-400 via-teal-400 to-cyan-500 font-mono text-sm font-bold text-zinc-950 shadow-lg shadow-emerald-500/20">
              SA
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="font-display text-base font-bold tracking-tight text-white">
                  SandboxAgent
                </h1>
                <span className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-emerald-300">
                  LangGraph
                </span>
              </div>
              <p className="text-xs text-zinc-400">
                Autonomous Self-Correcting Coding &amp; Verification Sandbox
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {health && (
              <div className="hidden items-center gap-2.5 rounded-full border border-zinc-800 bg-zinc-900/90 px-3.5 py-1.5 text-xs ring-1 ring-inset ring-white/[0.03] sm:flex">
                {renderSandboxPill(health)}
                <span className="text-zinc-700">|</span>
                <span className="font-mono text-zinc-300">
                  {health.llm_provider === "fake" ? "FakeLLM (Demo)" : health.llm_provider}
                </span>
              </div>
            )}

            <nav className="flex rounded-xl border border-zinc-800 bg-zinc-900/90 p-1 text-xs">
              <button
                type="button"
                onClick={() => setPage("workspace")}
                className={`rounded-lg px-3.5 py-1.5 font-medium transition ${
                  page === "workspace"
                    ? "bg-gradient-to-r from-emerald-500 to-teal-500 text-zinc-950 font-semibold shadow-sm shadow-emerald-500/25"
                    : "text-zinc-400 hover:text-zinc-100"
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
                    ? "bg-gradient-to-r from-emerald-500 to-teal-500 text-zinc-950 font-semibold shadow-sm shadow-emerald-500/25"
                    : "text-zinc-400 hover:text-zinc-100"
                }`}
              >
                History ({runs.length})
              </button>
            </nav>
          </div>
        </div>
      </header>

      <main className="relative z-10 mx-auto max-w-6xl px-4 py-6">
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
