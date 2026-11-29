import type { AttemptRecord, HealthStatus, RunDetail, RunSummary } from "../types";

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "/api";

export interface StreamCallbacks {
  onStarted?: (data: { run_id: string; task: string; max_retries: number; provider: string; model: string }) => void;
  onNodeCompleted?: (data: {
    run_id: string;
    node: "planner" | "coder" | "executor" | "critic" | "finalizer";
    attempt: number;
    status: string;
    total_tokens: number;
    total_cost_usd: number;
    loop_detected: boolean;
    plan: string[];
    acceptance_criteria: string[];
    critic_instruction: string;
  }) => void;
  onAttemptRecorded?: (attempt: AttemptRecord) => void;
  onCompleted?: (run: RunDetail) => void;
  onError?: (message: string) => void;
}

export async function fetchHealth(): Promise<HealthStatus> {
  const res = await fetch(`${API_BASE}/health`);
  if (!res.ok) {
    throw new Error(`Health check failed (${res.status})`);
  }
  return (await res.json()) as HealthStatus;
}

export async function fetchRuns(limit = 30, offset = 0): Promise<RunSummary[]> {
  const res = await fetch(`${API_BASE}/runs?limit=${limit}&offset=${offset}`);
  if (!res.ok) {
    throw new Error(`Failed to load runs (${res.status})`);
  }
  return (await res.json()) as RunSummary[];
}

export async function fetchRunDetail(runId: string): Promise<RunDetail> {
  const res = await fetch(`${API_BASE}/runs/${encodeURIComponent(runId)}`);
  if (!res.ok) {
    throw new Error(`Failed to load run ${runId} (${res.status})`);
  }
  return (await res.json()) as RunDetail;
}

export async function startRunStream(
  payload: { task: string; max_retries: number },
  callbacks: StreamCallbacks,
  signal?: AbortSignal,
): Promise<void> {
  const res = await fetch(`${API_BASE}/runs`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    signal,
  });

  if (!res.ok || !res.body) {
    const detail = await res.text();
    throw new Error(detail || `Run request failed (${res.status})`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  const processFrame = (frame: string) => {
    const lines = frame.split("\n");
    let eventName = "message";
    let dataRaw = "";
    for (const line of lines) {
      if (line.startsWith("event:")) {
        eventName = line.slice(6).trim();
      } else if (line.startsWith("data:")) {
        dataRaw += line.slice(5).trim();
      }
    }
    if (!dataRaw) return;
    const parsed = JSON.parse(dataRaw);
    if (eventName === "run_started") callbacks.onStarted?.(parsed);
    else if (eventName === "node_completed") callbacks.onNodeCompleted?.(parsed);
    else if (eventName === "attempt_recorded") callbacks.onAttemptRecorded?.(parsed.attempt_record);
    else if (eventName === "run_completed") callbacks.onCompleted?.(parsed);
    else if (eventName === "run_error") callbacks.onError?.(parsed.detail ?? "Unknown stream error");
  };

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const frames = buffer.split("\n\n");
    buffer = frames.pop() ?? "";
    for (const frame of frames) {
      if (frame.trim()) processFrame(frame);
    }
  }
  if (buffer.trim()) {
    processFrame(buffer);
  }
}
