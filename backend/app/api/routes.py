"""FastAPI routes with SSE streaming, run persistence, and rate limiting."""

from __future__ import annotations

import json
import logging
import time
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.agent.graph import build_agent_graph, make_initial_state
from app.agent.nodes import AgentDeps
from app.api.rate_limit import client_identifier
from app.api.schemas import (
    AttemptResponse,
    CreateRunRequest,
    HealthResponse,
    RunDetailResponse,
    RunSummaryResponse,
)
from app.models.run import AttemptORM, RunORM
from app.sandbox.runner import is_docker_available

logger = logging.getLogger(__name__)

router = APIRouter()


def _format_sse(event: str, payload: dict[str, Any]) -> str:
    """Format a Server-Sent Event frame."""
    return f"event: {event}\ndata: {json.dumps(payload, default=str)}\n\n"


def _orm_to_detail(run: RunORM) -> RunDetailResponse:
    """Convert a RunORM instance (with preloaded attempts) to RunDetailResponse."""
    attempts = [
        AttemptResponse(
            attempt=item.attempt,
            code=item.code,
            tests=item.tests,
            passed=item.passed,
            exit_code=item.exit_code,
            stdout=item.stdout,
            stderr=item.stderr,
            duration_ms=item.duration_ms,
            timed_out=item.timed_out,
            truncated=item.truncated,
            error_category=item.error_category,
            ast_warnings=json.loads(item.ast_warnings_json or "[]"),
            critic_notes=item.critic_notes,
            strategy_changed=item.strategy_changed,
        )
        for item in run.attempts
    ]
    return RunDetailResponse(
        id=run.id,
        task=run.task,
        status=run.status,
        provider=run.provider,
        model=run.model,
        max_retries=run.max_retries,
        total_attempts=run.total_attempts,
        passed=run.passed,
        total_tokens=run.total_tokens,
        total_cost_usd=run.total_cost_usd,
        duration_ms=run.duration_ms,
        created_at=run.created_at,
        plan=json.loads(run.plan_json or "[]"),
        acceptance_criteria=json.loads(run.acceptance_criteria_json or "[]"),
        final_code=run.final_code,
        final_tests=run.final_tests,
        final_summary=run.final_summary,
        attempts=attempts,
    )


async def _persist_run(
    session: AsyncSession,
    *,
    run_id: str,
    task: str,
    provider: str,
    model: str,
    max_retries: int,
    duration_ms: float,
    state: dict[str, Any],
) -> RunORM:
    """Persist completed run and its attempt history into SQLite."""
    history: list[dict[str, Any]] = list(state.get("history", []))
    run_orm = RunORM(
        id=run_id,
        task=task,
        status=str(state.get("status", "failed")),
        provider=provider,
        model=model,
        max_retries=max_retries,
        total_attempts=len(history),
        passed=bool(state.get("passed", False)),
        total_tokens=int(state.get("total_tokens", 0)),
        total_cost_usd=float(state.get("total_cost_usd", 0.0)),
        duration_ms=round(duration_ms, 2),
        plan_json=json.dumps(state.get("plan", [])),
        acceptance_criteria_json=json.dumps(state.get("acceptance_criteria", [])),
        final_code=str(state.get("code", "")),
        final_tests=str(state.get("tests", "")),
        final_summary=str(state.get("final_summary", "")),
        created_at=datetime.now(UTC),
    )
    for item in history:
        run_orm.attempts.append(
            AttemptORM(
                attempt=int(item.get("attempt", 1)),
                code=str(item.get("code", "")),
                tests=str(item.get("tests", "")),
                passed=bool(item.get("passed", False)),
                exit_code=int(item.get("exit_code", 1)),
                stdout=str(item.get("stdout", "")),
                stderr=str(item.get("stderr", "")),
                duration_ms=float(item.get("duration_ms", 0.0)),
                timed_out=bool(item.get("timed_out", False)),
                truncated=bool(item.get("truncated", False)),
                error_category=str(item.get("error_category", "")),
                ast_warnings_json=json.dumps(item.get("ast_warnings", [])),
                critic_notes=str(item.get("critic_notes", "")),
                strategy_changed=bool(item.get("strategy_changed", False)),
            )
        )
    session.add(run_orm)
    await session.commit()
    await session.refresh(run_orm, attribute_names=["attempts"])
    return run_orm


@router.get("/health", response_model=HealthResponse)
async def health_check(request: Request) -> HealthResponse:
    """Return API, Docker sandbox, and LLM provider readiness."""
    settings = request.app.state.settings
    docker_ok = is_docker_available()
    if docker_ok:
        backend_kind = "docker_sandbox"
    elif settings.sandbox_mode == "auto":
        backend_kind = "isolated_subprocess"
    else:
        backend_kind = "unavailable"
    return HealthResponse(
        status="ok",
        docker_available=docker_ok,
        sandbox_mode=settings.sandbox_mode,
        execution_backend=backend_kind,
        llm_provider=settings.llm_provider,
    )


@router.get("/runs", response_model=list[RunSummaryResponse])
async def list_runs(
    request: Request,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[RunSummaryResponse]:
    """List past SandboxAgent runs ordered newest first."""
    await request.app.state.rate_limiter.check(client_identifier(request))
    session_factory = request.app.state.session_factory
    async with session_factory() as session:
        stmt = select(RunORM).order_by(desc(RunORM.created_at)).limit(limit).offset(offset)
        rows = (await session.execute(stmt)).scalars().all()
    return [
        RunSummaryResponse(
            id=row.id,
            task=row.task,
            status=row.status,
            provider=row.provider,
            model=row.model,
            max_retries=row.max_retries,
            total_attempts=row.total_attempts,
            passed=row.passed,
            total_tokens=row.total_tokens,
            total_cost_usd=row.total_cost_usd,
            duration_ms=row.duration_ms,
            created_at=row.created_at,
        )
        for row in rows
    ]


@router.get("/runs/{run_id}", response_model=RunDetailResponse)
async def get_run(run_id: str, request: Request) -> RunDetailResponse:
    """Fetch complete history and attempt diffs for a single run."""
    await request.app.state.rate_limiter.check(client_identifier(request))
    session_factory = request.app.state.session_factory
    async with session_factory() as session:
        stmt = (
            select(RunORM)
            .where(RunORM.id == run_id)
            .options(selectinload(RunORM.attempts))
        )
        run_orm = (await session.execute(stmt)).scalar_one_or_none()
    if run_orm is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")
    return _orm_to_detail(run_orm)


@router.post("/runs")
async def create_run_stream(payload: CreateRunRequest, request: Request) -> StreamingResponse:
    """Create a coding run and stream LangGraph node events over SSE."""
    await request.app.state.rate_limiter.check(client_identifier(request))

    settings = request.app.state.settings
    llm = request.app.state.llm_client
    sandbox_fn = request.app.state.sandbox_fn
    session_factory = request.app.state.session_factory

    max_retries = payload.max_retries if payload.max_retries is not None else settings.max_retries
    token_budget = (
        payload.token_budget if payload.token_budget is not None else settings.token_budget
    )
    cost_budget = (
        payload.cost_budget_usd
        if payload.cost_budget_usd is not None
        else settings.cost_budget_usd
    )

    run_id = str(uuid.uuid4())
    deps = AgentDeps(llm=llm, sandbox_fn=sandbox_fn, sandbox_timeout=settings.sandbox_timeout)
    graph = build_agent_graph(deps)
    initial_state = make_initial_state(
        payload.task,
        max_retries=max_retries,
        token_budget=token_budget,
        cost_budget_usd=cost_budget,
    )

    async def event_stream() -> AsyncIterator[str]:
        started = time.monotonic()
        merged: dict[str, Any] = dict(initial_state)
        provider = getattr(llm, "provider_name", settings.llm_provider)
        model = str(getattr(llm, "model", settings.llm_model or "unknown"))

        yield _format_sse(
            "run_started",
            {
                "run_id": run_id,
                "task": payload.task,
                "max_retries": max_retries,
                "provider": provider,
                "model": model,
            },
        )

        try:
            async for chunk in graph.astream(initial_state, stream_mode="updates"):
                for node_name, update in chunk.items():
                    if isinstance(update, dict):
                        merged.update(update)
                        yield _format_sse(
                            "node_completed",
                            {
                                "run_id": run_id,
                                "node": node_name,
                                "attempt": merged.get("attempt", 0),
                                "status": merged.get("status", "running"),
                                "total_tokens": merged.get("total_tokens", 0),
                                "total_cost_usd": merged.get("total_cost_usd", 0.0),
                                "loop_detected": merged.get("loop_detected", False),
                                "plan": merged.get("plan", []),
                                "acceptance_criteria": merged.get("acceptance_criteria", []),
                                "critic_instruction": merged.get("critic_instruction", ""),
                                "static_warnings": merged.get("static_warnings", []),
                            },
                        )
                        if node_name in {"executor", "critic"} and merged.get("history"):
                            yield _format_sse(
                                "attempt_recorded",
                                {
                                    "run_id": run_id,
                                    "attempt_record": merged["history"][-1],
                                },
                            )

            duration_ms = (time.monotonic() - started) * 1000.0
            async with session_factory() as session:
                run_orm = await _persist_run(
                    session,
                    run_id=run_id,
                    task=payload.task,
                    provider=provider,
                    model=model,
                    max_retries=max_retries,
                    duration_ms=duration_ms,
                    state=merged,
                )
            detail = _orm_to_detail(run_orm)
            yield _format_sse("run_completed", detail.model_dump(mode="json"))

        except Exception as exc:
            logger.exception("Error while streaming run %s", run_id)
            duration_ms = (time.monotonic() - started) * 1000.0
            merged["status"] = "failed"
            merged["final_summary"] = f"Run terminated with error: {exc}"
            async with session_factory() as session:
                await _persist_run(
                    session,
                    run_id=run_id,
                    task=payload.task,
                    provider=provider,
                    model=model,
                    max_retries=max_retries,
                    duration_ms=duration_ms,
                    state=merged,
                )
            yield _format_sse("run_error", {"run_id": run_id, "detail": str(exc)})

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
