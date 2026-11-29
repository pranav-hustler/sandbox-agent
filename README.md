# SandboxAgent

[![CI](https://github.com/pranav-hustler/sandbox-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/pranav-hustler/sandbox-agent/actions/workflows/ci.yml)

An autonomous, observable coding agent that plans tasks, generates Python code and `pytest` suites, executes untrusted code inside an ephemeral locked-down Docker sandbox, and self-corrects from execution tracebacks with loop detection and token/cost budgets.

- **Live Demo (Unified App & API)**: https://backend-production-c5052f51.up.railway.app
- **API Docs (Swagger UI)**: https://backend-production-c5052f51.up.railway.app/docs

> Note: The hosted Railway demo runs with `LLM_PROVIDER=fake` and `SANDBOX_MODE=auto` (isolated subprocess execution because Railway containers do not expose a Docker daemon socket). Full ephemeral Docker container isolation runs via `docker compose up --build` and in GitHub Actions CI.

---

## Architecture

```mermaid
flowchart LR
    UI["React + TS + Tailwind UI\n(SSE Live Timeline & Diff)"] -->|POST /runs SSE| API["FastAPI API\n(Pydantic v2 + Rate Limiter)"]
    API -->|Persist & Query| DB[("SQLite / SQLAlchemy")]
    API --> LG["LangGraph State Machine\n(planner → coder → executor → critic → finalizer)"]
    LG -->|Provider-Agnostic Interface| LLM["LLMClient\n(Gemini / OpenAI / Anthropic / FakeLLM)"]
    LG -->|AST Pre-Check| AST["AST Static Guardrail\n(non-blocking warnings)"]
    LG -->|Tar Stream Injection| SB["DockerSandboxRunner\n(Ephemeral Hardened Container)"]
```

## LangGraph Workflow

```mermaid
stateDiagram-v2
    [*] --> planner
    planner --> coder: budget ok
    planner --> finalizer: budget exceeded
    coder --> executor: AST pre-check + budget ok
    coder --> finalizer: budget exceeded
    executor --> finalizer: passed OR max_retries OR budget exceeded
    executor --> critic: failed & retries remaining
    critic --> coder: targeted fix (or strategy shift if loop detected)
    critic --> finalizer: budget exceeded
    finalizer --> [*]
```

- **Loop detection**: Execution errors are normalized (`normalize_error_signature`) by stripping line numbers and memory addresses. If the same signature repeats twice, `loop_detected` flips to `True` and the `critic` is required to propose a fundamentally different strategy.
- **Prompt-injection defense**: Task text, generated code, `stdout`, and `stderr` are wrapped in `<untrusted_*>` delimiters, and system prompts instruct every node to ignore directives embedded inside execution outputs.
- **Hard budget stop**: Every LLM call updates cumulative token and USD cost totals; exceeding `TOKEN_BUDGET` or `COST_BUDGET_USD` stops the graph cleanly at `finalizer`.

---

## Sandbox Security Model

Every execution spins up a fresh container via `docker-py` (`backend/app/sandbox/runner.py`) and tears it down in a `finally` block:

| Control | Configuration | Threat Mitigated |
| --- | --- | --- |
| Network isolation | `network_mode="none"` | Data exfiltration, SSRF, C2 callbacks, package downloads |
| Memory ceiling | `mem_limit="256m"`, `memswap_limit="256m"` | Memory bombs & swap exhaustion |
| CPU quota | `nano_cpus=500_000_000` (0.5 core) | Host CPU starvation |
| Process cap | `pids_limit=64` | Fork bombs (`os.fork()` loops) |
| Root filesystem | `read_only=True` | System binary/config tampering outside `/workspace` |
| Writable scratch | `tmpfs={"/workspace": "rw,nosuid,nodev,noexec,size=64m"}` | Unbounded disk fill & native binary execution in `/workspace` |
| Privilege drop | `user="1000:1000"`, `cap_drop=["ALL"]`, `no-new-privileges:true` | Root escalation & Linux capability abuse |
| Hard timeout | Thread-enforced `timeout=10s` + `container.kill()` | Infinite loops & hanging I/O |
| Output cap | Combined `stdout + stderr <= 20 KB` | Log flooding & memory bloat in parent API |
| Code injection | In-memory tar stream (`put_archive`) | Shell string interpolation & command injection |
| Static guardrail | AST pre-check (`ast_check.py`) | Logs `os.system`, `subprocess`, `socket`, `eval`/`exec`, `ctypes` warnings |

Security coverage is verified by `backend/tests/test_sandbox_unit.py` (mocked Docker SDK) and `backend/tests/test_sandbox_security.py` (live Docker tests covering network access, fork bombs, infinite loops, memory bombs, writes outside `/workspace`, and host file reads; skipped automatically if Docker is unavailable).

---

## Evaluation Results (Single-Shot vs. Critic Loop)

The `evals/` harness evaluates 32 tasks (22 HumanEval / standard algorithmic tasks + 10 custom edge-case tasks engineered to trigger first-attempt bugs) comparing `max_retries=0` (single-shot) against `max_retries=4` (critic self-correction loop).

Below is the verified deterministic baseline run (`FakeLLM` + `inprocess_fallback`, see [`evals/results/eval_results.md`](evals/results/eval_results.md)):

| Configuration | Max Retries | pass@1 (%) | pass@final (%) | Avg Attempts (Success) | Avg Latency (ms) | Avg Tokens | Avg Cost (USD) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Single-Shot (no critic) | 0 | 71.9% | 71.9% | 1.00 | 4.3 | 540.0 | $0.00054 |
| Self-Correcting (critic loop) | 4 | 71.9% | 100.0% | 1.28 | 2.2 | 641.2 | $0.00064 |

**Failure-Category Breakdown**:
- **Single-Shot (no critic)**: `assertion_error`: 7, `runtime_error`: 2
- **Self-Correcting (critic loop)**: None (100% passed)

![Single-Shot vs Critic Self-Correction Comparison](evals/results/eval_comparison.png)

To run the benchmark against Hugging Face `openai/openai_humaneval`, a live LLM provider, and the Docker sandbox:

```bash
LLM_PROVIDER=gemini GEMINI_API_KEY=... python evals/run_eval.py --provider gemini --sandbox docker
```

---

## Quickstart

### One-Command Docker Compose Setup

```bash
cp .env.example .env
# Optional: set LLM_PROVIDER=gemini|openai|anthropic and your API key in .env
docker compose up --build
```

- **Frontend UI**: http://localhost:5173
- **Backend API**: http://localhost:8000 (Swagger docs at `/docs`, health check at `/health`)

### Local Development

**Backend (Python 3.11+)**:
```bash
cd backend
uv venv --python 3.11 .venv
uv pip install --python .venv/bin/python -e ".[dev,evals]"
.venv/bin/uvicorn app.main:app --reload
```

**Frontend (Node 20+)**:
```bash
cd frontend
npm install
npm run dev
```

**Quality Checks & Tests**:
```bash
cd backend
.venv/bin/ruff check app tests ../evals
.venv/bin/mypy app
.venv/bin/pytest -v
```

---

## UI Preview

- **Live Workspace & SSE Timeline**: `[Screenshot / GIF Placeholder — Workspace Live Timeline]`
- **Side-by-Side Attempt Diff & Stdout/Stderr Inspector**: `[Screenshot / GIF Placeholder — Attempt N vs N+1 Diff]`
- **Run History View**: `[Screenshot / GIF Placeholder — Run History Table]`

---

## Design Decisions and Limitations

1. **Tar-stream injection into `/workspace` tmpfs vs. host bind mounts**: Because the API container itself may run inside Docker Compose (mounting `/var/run/docker.sock`), host bind mounts from a container-local `/tmp` path fail across container boundaries. Injecting `solution.py` and `test_solution.py` via an in-memory `put_archive` tar stream works identically locally and over `docker.sock` with zero shell interpolation.
2. **AST pre-check is advisory, not a security boundary**: Static AST scanning catches naive dangerous calls early for observability/logging, while true containment relies exclusively on Linux namespaces, cgroups, `read_only` rootfs, and dropped capabilities in Docker.
3. **Graceful Docker fallback for unit/CI testing**: Live container security tests (`test_sandbox_security.py`) skip cleanly when a Docker daemon is unavailable locally and execute against the real daemon in GitHub Actions (`.github/workflows/ci.yml`).
4. **In-memory sliding-window rate limiter**: Sufficient for single-instance FastAPI deployments; multi-replica production deployments should swap `SlidingWindowRateLimiter` for a Redis-backed limiter.
5. **Single-file Python solution scope**: The current runner targets single-module `solution.py` + `test_solution.py` tasks; multi-file repository edits would require multi-file diff patching and dependency caching in the sandbox image.
