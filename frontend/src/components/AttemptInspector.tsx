import { useState } from "react";
import type { AttemptRecord } from "../types";

interface AttemptInspectorProps {
  attempts: AttemptRecord[];
}

export function AttemptInspector({ attempts }: AttemptInspectorProps) {
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [streamTab, setStreamTab] = useState<"stdout" | "stderr" | "code" | "tests">("stdout");
  const [copied, setCopied] = useState(false);

  if (attempts.length === 0) {
    return null;
  }

  const idx = Math.min(selectedIdx, attempts.length - 1);
  const active = attempts[idx];

  const handleCopyCode = async () => {
    await navigator.clipboard.writeText(active.code);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <div className="rounded-2xl border border-zinc-800/90 bg-zinc-900/75 p-5 shadow-2xl shadow-black/40 backdrop-blur-md ring-1 ring-inset ring-white/[0.04]">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-display text-xs font-semibold uppercase tracking-wider text-zinc-200">
          Sandbox Execution &amp; Critic Inspector
        </h2>
        <div className="flex flex-wrap gap-1.5">
          {attempts.map((att, i) => (
            <button
              key={att.attempt}
              type="button"
              onClick={() => setSelectedIdx(i)}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-medium transition ${
                i === idx
                  ? "border-emerald-500/60 bg-emerald-500/15 text-white"
                  : "border-zinc-800 bg-zinc-950 text-zinc-400 hover:border-zinc-700 hover:text-zinc-200"
              }`}
            >
              <span>Attempt #{att.attempt}</span>
              <span
                className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${
                  att.passed
                    ? "bg-emerald-500/20 text-emerald-300"
                    : "bg-rose-500/20 text-rose-300"
                }`}
              >
                {att.passed ? "PASS" : "FAIL"}
              </span>
            </button>
          ))}
        </div>
      </div>

      <div className="mb-3 flex flex-wrap items-center gap-3 text-xs text-zinc-400">
        <span
          className={`rounded-full px-2.5 py-0.5 font-semibold uppercase ${
            active.passed
              ? "border border-emerald-500/30 bg-emerald-500/15 text-emerald-300"
              : "border border-rose-500/30 bg-rose-500/15 text-rose-300"
          }`}
        >
          {active.passed ? "Passed" : `Failed (${active.error_category})`}
        </span>
        <span className="font-mono">Exit: {active.exit_code}</span>
        <span className="font-mono">{active.duration_ms.toFixed(1)} ms</span>
        {active.timed_out && (
          <span className="rounded border border-amber-500/30 bg-amber-500/15 px-2 py-0.5 text-amber-300">
            Timed out
          </span>
        )}
        {active.truncated && (
          <span className="rounded border border-zinc-700 bg-zinc-800 px-2 py-0.5 text-zinc-300">
            Truncated (&le;20 KB)
          </span>
        )}
        {active.strategy_changed && (
          <span className="rounded border border-cyan-500/30 bg-cyan-500/15 px-2 py-0.5 text-cyan-300">
            Strategy Changed
          </span>
        )}
      </div>

      {active.ast_warnings.length > 0 && (
        <div className="mb-3 rounded-xl border border-amber-500/30 bg-amber-950/30 p-3 text-xs text-amber-200">
          <div className="mb-1 font-semibold">AST Static Pre-Check Warnings</div>
          <ul className="list-inside list-disc space-y-0.5">
            {active.ast_warnings.map((w, i) => (
              <li key={i}>
                Line {w.line} [{w.rule}]: {w.message}
              </li>
            ))}
          </ul>
        </div>
      )}

      {active.critic_notes && (
        <div className="mb-3 rounded-xl border border-rose-500/30 bg-rose-950/30 p-3 text-xs text-rose-200">
          <span className="font-semibold text-rose-300">Critic Diagnosis: </span>
          {active.critic_notes}
        </div>
      )}

      {/* Terminal Chrome */}
      <div className="overflow-hidden rounded-xl border border-zinc-800 bg-[#070709]">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-800/90 bg-zinc-950/90 px-3.5 py-2 text-xs">
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-rose-500/80" />
              <span className="h-2.5 w-2.5 rounded-full bg-amber-500/80" />
              <span className="h-2.5 w-2.5 rounded-full bg-emerald-500/80" />
            </div>
            <div className="flex gap-1">
              {(["stdout", "stderr", "code", "tests"] as const).map((tab) => (
                <button
                  key={tab}
                  type="button"
                  onClick={() => setStreamTab(tab)}
                  className={`rounded-md px-2.5 py-1 font-mono text-[11px] uppercase transition ${
                    streamTab === tab
                      ? "bg-zinc-800 text-emerald-300"
                      : "text-zinc-400 hover:text-zinc-200"
                  }`}
                >
                  {tab}
                </button>
              ))}
            </div>
          </div>

          <button
            type="button"
            onClick={handleCopyCode}
            className="rounded-md border border-zinc-800 bg-zinc-900 px-2.5 py-1 font-mono text-[11px] text-zinc-300 transition hover:border-emerald-500/50 hover:text-emerald-300"
          >
            {copied ? "Copied!" : "Copy solution.py"}
          </button>
        </div>

        <pre className="max-h-72 overflow-auto p-4 font-mono text-xs leading-relaxed text-zinc-200">
          {streamTab === "stdout" && (active.stdout || "(empty stdout)")}
          {streamTab === "stderr" && (active.stderr || "(empty stderr)")}
          {streamTab === "code" && (active.code || "(no code)")}
          {streamTab === "tests" && (active.tests || "(no tests)")}
        </pre>
      </div>
    </div>
  );
}
