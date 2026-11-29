export type AgentNodeName = "planner" | "coder" | "executor" | "critic" | "finalizer";

export interface ASTWarning {
  rule: string;
  message: string;
  line: number;
  severity: "warning" | "high";
}

export interface AttemptRecord {
  attempt: number;
  code: string;
  tests: string;
  passed: boolean;
  exit_code: number;
  stdout: string;
  stderr: string;
  duration_ms: number;
  timed_out: boolean;
  truncated: boolean;
  error_category: string;
  ast_warnings: ASTWarning[];
  critic_notes: string;
  strategy_changed: boolean;
}

export interface RunSummary {
  id: string;
  task: string;
  status: string;
  provider: string;
  model: string;
  max_retries: number;
  total_attempts: number;
  passed: boolean;
  total_tokens: number;
  total_cost_usd: number;
  duration_ms: number;
  created_at: string;
}

export interface RunDetail extends RunSummary {
  plan: string[];
  acceptance_criteria: string[];
  final_code: string;
  final_tests: string;
  final_summary: string;
  attempts: AttemptRecord[];
}

export interface HealthStatus {
  status: string;
  docker_available: boolean;
  sandbox_mode?: string;
  execution_backend?: "docker_sandbox" | "isolated_subprocess" | "unavailable";
  llm_provider: string;
  version: string;
}

export interface TimelineEvent {
  id: string;
  node: AgentNodeName;
  attempt: number;
  status: string;
  loopDetected: boolean;
  totalTokens: number;
  totalCostUsd: number;
  criticInstruction: string;
  timestamp: string;
}
