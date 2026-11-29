"""Async API tests for FastAPI routes, SSE streaming, persistence, and rate limiting."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
from httpx import ASGITransport

from app.api.rate_limit import SlidingWindowRateLimiter
from app.core.config import Settings
from app.llm.fake import FakeLLM
from app.main import create_app
from app.sandbox.runner import ExecutionResult


def _parse_sse_events(body: str) -> list[tuple[str, dict[str, object]]]:
    events: list[tuple[str, dict[str, object]]] = []
    for frame in body.strip().split("\n\n"):
        if not frame.strip():
            continue
        event_name = "message"
        data_line = "{}"
        for line in frame.splitlines():
            if line.startswith("event:"):
                event_name = line.split(":", 1)[1].strip()
            elif line.startswith("data:"):
                data_line = line.split(":", 1)[1].strip()
        events.append((event_name, json.loads(data_line)))
    return events


def _mock_sandbox(code: str, _tests: str, _timeout: int) -> ExecutionResult:
    passed = "a + b" in code
    return ExecutionResult(
        passed=passed,
        exit_code=0 if passed else 1,
        stdout="1 passed\n" if passed else "",
        stderr="" if passed else "AssertionError: wrong operation",
        duration_ms=9.5,
        error_category="passed" if passed else "assertion_error",
    )


@pytest.fixture
async def api_client(tmp_path: Path) -> AsyncIterator[httpx.AsyncClient]:
    db_file = tmp_path / "test_runs.db"
    settings = Settings(
        llm_provider="fake",
        database_url=f"sqlite+aiosqlite:///{db_file}",
        rate_limit_requests=20,
        rate_limit_window_seconds=60,
    )
    llm = FakeLLM(
        [
            json.dumps({"steps": ["Write add"], "acceptance_criteria": ["add(2,3)==5"]}),
            json.dumps({"code": "def add(a, b): return a - b", "tests": "def test(): pass"}),
            json.dumps(
                {
                    "root_cause": "Wrong operator",
                    "fix_instruction": "Use + instead of -",
                    "alternative_strategy": "",
                }
            ),
            json.dumps({"code": "def add(a, b): return a + b", "tests": "def test(): pass"}),
            json.dumps({"summary": "Solved after 1 self-correction."}),
        ]
    )
    app = create_app(
        settings=settings,
        llm_client=llm,
        sandbox_fn=_mock_sandbox,
        rate_limiter=SlidingWindowRateLimiter(max_requests=20, window_seconds=60),
    )
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            yield client


async def test_health_endpoint(api_client: httpx.AsyncClient) -> None:
    resp = await api_client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["llm_provider"] == "fake"
    assert isinstance(data["docker_available"], bool)
    assert data["execution_backend"] in {"docker_sandbox", "isolated_subprocess", "unavailable"}


async def test_post_runs_streams_sse_and_persists_history(api_client: httpx.AsyncClient) -> None:
    resp = await api_client.post(
        "/runs",
        json={"task": "Write a function add(a, b) that sums two numbers", "max_retries": 4},
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/event-stream")

    events = _parse_sse_events(resp.text)
    event_names = [name for name, _ in events]
    assert event_names[0] == "run_started"
    assert "node_completed" in event_names
    assert "attempt_recorded" in event_names
    assert event_names[-1] == "run_completed"

    completed_payload = events[-1][1]
    run_id = str(completed_payload["id"])
    assert completed_payload["passed"] is True
    assert completed_payload["total_attempts"] == 2

    list_resp = await api_client.get("/runs")
    assert list_resp.status_code == 200
    runs = list_resp.json()
    assert len(runs) == 1
    assert runs[0]["id"] == run_id

    detail_resp = await api_client.get(f"/runs/{run_id}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert len(detail["attempts"]) == 2
    assert detail["attempts"][0]["passed"] is False
    assert "Wrong operator" in detail["attempts"][0]["critic_notes"]
    assert detail["attempts"][1]["passed"] is True


async def test_get_missing_run_returns_404(api_client: httpx.AsyncClient) -> None:
    resp = await api_client.get("/runs/nonexistent-id")
    assert resp.status_code == 404


async def test_post_runs_validates_payload(api_client: httpx.AsyncClient) -> None:
    resp = await api_client.post("/runs", json={"task": "ab"})
    assert resp.status_code == 422


async def test_rate_limiter_enforces_429(tmp_path: Path) -> None:
    settings = Settings(
        llm_provider="fake",
        database_url=f"sqlite+aiosqlite:///{tmp_path / 'rl.db'}",
    )
    app = create_app(
        settings=settings,
        llm_client=FakeLLM(),
        sandbox_fn=_mock_sandbox,
        rate_limiter=SlidingWindowRateLimiter(max_requests=2, window_seconds=60),
    )
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            assert (await client.get("/runs")).status_code == 200
            assert (await client.get("/runs")).status_code == 200
            third = await client.get("/runs")
            assert third.status_code == 429
            assert "Retry-After" in third.headers


async def test_unified_spa_static_serving(tmp_path: Path) -> None:
    static_dir = tmp_path / "static"
    assets_dir = static_dir / "assets"
    assets_dir.mkdir(parents=True)
    (static_dir / "index.html").write_text("<html><body>SandboxAgent UI</body></html>")
    (assets_dir / "app.js").write_text("console.log('ok');")

    settings = Settings(
        llm_provider="fake",
        database_url=f"sqlite+aiosqlite:///{tmp_path / 'spa.db'}",
        static_dir=str(static_dir),
    )
    app = create_app(settings=settings, llm_client=FakeLLM(), sandbox_fn=_mock_sandbox)
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            root = await client.get("/")
            assert root.status_code == 200
            assert "SandboxAgent UI" in root.text
            asset = await client.get("/assets/app.js")
            assert asset.status_code == 200
            health = await client.get("/health")
            assert health.status_code == 200
            assert (await client.get("/runs/unknown-id")).status_code == 404
