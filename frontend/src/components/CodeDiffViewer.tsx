import { useMemo, useState } from "react";
import type { AttemptRecord } from "../types";

interface DiffRow {
  leftNum: number | null;
  leftText: string;
  rightNum: number | null;
  rightText: string;
  kind: "same" | "removed" | "added" | "changed";
}

function computeSideBySideDiff(leftCode: string, rightCode: string): DiffRow[] {
  const a = leftCode.split("\n");
  const b = rightCode.split("\n");
  const m = a.length;
  const n = b.length;

  const dp: number[][] = Array.from({ length: m + 1 }, () => Array<number>(n + 1).fill(0));
  for (let i = m - 1; i >= 0; i--) {
    for (let j = n - 1; j >= 0; j--) {
      if (a[i] === b[j]) {
        dp[i][j] = dp[i + 1][j + 1] + 1;
      } else {
        dp[i][j] = Math.max(dp[i + 1][j], dp[i][j + 1]);
      }
    }
  }

  const rows: DiffRow[] = [];
  let i = 0;
  let j = 0;
  while (i < m && j < n) {
    if (a[i] === b[j]) {
      rows.push({
        leftNum: i + 1,
        leftText: a[i],
        rightNum: j + 1,
        rightText: b[j],
        kind: "same",
      });
      i++;
      j++;
    } else if (dp[i + 1][j] >= dp[i][j + 1]) {
      if (dp[i][j + 1] === dp[i + 1][j] && i + 1 <= m && j + 1 <= n) {
        rows.push({
          leftNum: i + 1,
          leftText: a[i],
          rightNum: j + 1,
          rightText: b[j],
          kind: "changed",
        });
        i++;
        j++;
      } else {
        rows.push({
          leftNum: i + 1,
          leftText: a[i],
          rightNum: null,
          rightText: "",
          kind: "removed",
        });
        i++;
      }
    } else {
      rows.push({
        leftNum: null,
        leftText: "",
        rightNum: j + 1,
        rightText: b[j],
        kind: "added",
      });
      j++;
    }
  }

  while (i < m) {
    rows.push({
      leftNum: i + 1,
      leftText: a[i],
      rightNum: null,
      rightText: "",
      kind: "removed",
    });
    i++;
  }
  while (j < n) {
    rows.push({
      leftNum: null,
      leftText: "",
      rightNum: j + 1,
      rightText: b[j],
      kind: "added",
    });
    j++;
  }
  return rows;
}

interface CodeDiffViewerProps {
  attempts: AttemptRecord[];
}

export function CodeDiffViewer({ attempts }: CodeDiffViewerProps) {
  const [leftIdx, setLeftIdx] = useState(0);
  const [rightIdx, setRightIdx] = useState(1);

  const safeLeftIdx = Math.min(leftIdx, Math.max(attempts.length - 1, 0));
  const safeRightIdx =
    attempts.length > 1 ? Math.min(Math.max(rightIdx, 1), attempts.length - 1) : 0;

  const leftAttempt = attempts[safeLeftIdx];
  const rightAttempt = attempts[safeRightIdx];

  const diffRows = useMemo(() => {
    if (!leftAttempt || !rightAttempt) return [];
    return computeSideBySideDiff(leftAttempt.code, rightAttempt.code);
  }, [leftAttempt, rightAttempt]);

  if (attempts.length === 0) {
    return null;
  }

  return (
    <div className="rounded-2xl border border-zinc-800/90 bg-zinc-900/75 p-5 shadow-2xl shadow-black/40 backdrop-blur-md ring-1 ring-inset ring-white/[0.04]">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-display text-xs font-semibold uppercase tracking-wider text-zinc-200">
          Side-by-Side Code Diff
        </h2>
        {attempts.length > 1 ? (
          <div className="flex items-center gap-2 text-xs">
            <select
              value={safeLeftIdx}
              onChange={(e) => setLeftIdx(Number(e.target.value))}
              className="rounded-lg border border-zinc-800 bg-zinc-950 px-2.5 py-1 text-zinc-200"
            >
              {attempts.map((att, idx) => (
                <option key={att.attempt} value={idx}>
                  Attempt #{att.attempt}
                </option>
              ))}
            </select>
            <span className="text-zinc-500">vs</span>
            <select
              value={safeRightIdx}
              onChange={(e) => setRightIdx(Number(e.target.value))}
              className="rounded-lg border border-zinc-800 bg-zinc-950 px-2.5 py-1 text-zinc-200"
            >
              {attempts.map((att, idx) => (
                <option key={att.attempt} value={idx}>
                  Attempt #{att.attempt}
                </option>
              ))}
            </select>
          </div>
        ) : (
          <span className="text-xs text-zinc-500">Single attempt (Attempt #1)</span>
        )}
      </div>

      <div className="overflow-x-auto rounded-xl border border-zinc-800 bg-[#070709] font-mono text-xs">
        <div className="grid grid-cols-2 border-b border-zinc-800 bg-zinc-950/90 px-3 py-2 font-semibold text-zinc-400">
          <span>Attempt #{leftAttempt.attempt}</span>
          <span>Attempt #{rightAttempt.attempt}</span>
        </div>
        <div className="max-h-80 overflow-y-auto">
          {diffRows.map((row, idx) => {
            const leftBg =
              row.kind === "removed" || row.kind === "changed"
                ? "bg-rose-500/15 text-rose-200"
                : "text-zinc-300";
            const rightBg =
              row.kind === "added" || row.kind === "changed"
                ? "bg-emerald-500/15 text-emerald-200"
                : "text-zinc-300";
            return (
              <div key={idx} className="grid grid-cols-2 border-b border-zinc-900/80">
                <div className={`flex gap-2 px-2.5 py-0.5 ${leftBg}`}>
                  <span className="w-7 shrink-0 select-none text-right text-zinc-600">
                    {row.leftNum ?? ""}
                  </span>
                  <pre className="whitespace-pre-wrap break-all">{row.leftText}</pre>
                </div>
                <div className={`flex gap-2 border-l border-zinc-800/80 px-2.5 py-0.5 ${rightBg}`}>
                  <span className="w-7 shrink-0 select-none text-right text-zinc-600">
                    {row.rightNum ?? ""}
                  </span>
                  <pre className="whitespace-pre-wrap break-all">{row.rightText}</pre>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
