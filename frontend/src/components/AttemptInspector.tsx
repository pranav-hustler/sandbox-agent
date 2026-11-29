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
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-700">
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
                  ? "border-slate-900 bg-slate-900 text-white"
                  : "border-slate-200 bg-slate-50 text-slate-700 hover:border-slate-300"
              }`}
            >
              <span>Attempt #{att.attempt}</span>
              <span
                className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${
                  att.passed
                    ? "bg-emerald-500/20 text-emerald-700"
                    : "bg-rose-500/20 text-rose-700"
                } ${i === idx ? (att.passed ? "!bg-emerald-400/20 !text-emerald-300" : "!bg-rose-400/20 !text-rose-300") : ""}`}
              >
                {att.passed ? "PASS" : "FAIL"}
              </span>
            </button>
          ))}
        </div>
      </div>

      <div className="mb-3 flex flex-wrap items-center gap-3 text-xs text-slate-500">
        <span
          className={`rounded-full px-2.5 py-0.5 font-semibold uppercase ${
            active.passed
              ? "border border-emerald-200 bg-emerald-50 text-emerald-700"
              : "border border-rose-200 bg-rose-50 text-rose-700"
          }`}
        >
          {active.passed ? "Passed" : `Failed (${active.error_category})`}
        </span>
        <span className="font-mono">Exit: {active.exit_code}</span>
        <span className="font-mono">{active.duration_ms.toFixed(1)} ms</span>
        {active.timed_out && (
          <span className="rounded border border-amber-200 bg-amber-50 px-2 py-0.5 text-amber-700">
            Timed out
          </span>
        )}
        {active.truncated && (
          <span className="rounded border border-slate-200 bg-slate-100 px-2 py-0.5 text-slate-600">
            Truncated (&le;20 KB)
          </span>
        )}
        {active.strategy_changed && (
          <span className="rounded border border-sky-200 bg-sky-50 px-2 py-0.5 text-sky-700">
            Strategy Changed
          </span>
        )}
      </div>

      {active.ast_warnings.length > 0 && (
        <div className="mb-3 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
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
        <div className="mb-3 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
          <span className="font-semibold text-rose-900">Critic Diagnosis: </span>
          {active.critic_notes}
        </div>
      )}

      <div className="mb-2 flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-2 text-xs">
        <div className="flex gap-1.5">
          {(["stdout", "stderr", "code", "tests"] as const).map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => setStreamTab(tab)}
              className={`rounded-md px-2.5 py-1 font-mono uppercase transition ${
                streamTab === tab
                  ? "bg-slate-900 text-white"
                  : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
              }`}
            >
              {tab}
            </button>
          ))}
        </div>
        <button
          type="button"
          onClick={handleCopyCode}
          className="rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1 font-mono text-[11px] text-slate-700 hover:bg-slate-100"
        >
          {copied ? "Copied!" : "Copy solution.py"}
        </button>
      </div>

      <pre className="max-h-72 overflow-auto rounded-lg bg-slate-900 p-4 font-mono text-xs leading-relaxed text-slate-100">
        {streamTab === "stdout" && (active.stdout || "(empty stdout)")}
        {streamTab === "stderr" && (active.stderr || "(empty stderr)")}
        {streamTab === "code" && (active.code || "(no code)")}
        {streamTab === "tests" && (active.tests || "(no tests)")}
      </pre>
    </div>
  );
}
