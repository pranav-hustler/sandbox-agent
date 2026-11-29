"""FastAPI application entrypoint and dependency wiring."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.rate_limit import SlidingWindowRateLimiter
from app.api.routes import router
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.llm.base import LLMClient
from app.llm.factory import create_llm_client
from app.models.db import create_engine_and_sessionmaker, init_db
from app.sandbox.runner import ExecutionResult, run_auto
from app.sandbox.runner import run as default_sandbox_run


def create_app(
    *,
    settings: Settings | None = None,
    llm_client: LLMClient | None = None,
    sandbox_fn: Callable[[str, str, int], ExecutionResult] | None = None,
    rate_limiter: SlidingWindowRateLimiter | None = None,
) -> FastAPI:
    """Build and configure the FastAPI application."""
    configure_logging()
    cfg = settings or get_settings()
    engine, session_factory = create_engine_and_sessionmaker(cfg.database_url)

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        await init_db(engine)
        yield
        await engine.dispose()

    application = FastAPI(
        title=cfg.app_name,
        version="0.1.0",
        lifespan=lifespan,
    )
    origins = [origin.strip() for origin in cfg.cors_origins.split(",") if origin.strip()]
    application.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.state.settings = cfg
    application.state.engine = engine
    application.state.session_factory = session_factory
    application.state.llm_client = llm_client or create_llm_client(cfg)
    default_fn = run_auto if cfg.sandbox_mode == "auto" else default_sandbox_run
    application.state.sandbox_fn = sandbox_fn or default_fn
    application.state.rate_limiter = rate_limiter or SlidingWindowRateLimiter(
        max_requests=cfg.rate_limit_requests,
        window_seconds=cfg.rate_limit_window_seconds,
    )

    application.include_router(router)

    static_root = Path(cfg.static_dir) if cfg.static_dir else None
    if static_root is not None and (static_root / "index.html").is_file():
        assets_dir = static_root / "assets"
        if assets_dir.is_dir():
            application.mount(
                "/assets",
                StaticFiles(directory=str(assets_dir)),
                name="assets",
            )

        index_file = static_root / "index.html"

        @application.get("/", include_in_schema=False)
        async def serve_spa_root() -> FileResponse:
            return FileResponse(index_file)

        @application.get("/{full_path:path}", include_in_schema=False)
        async def serve_spa_fallback(full_path: str) -> FileResponse:
            if full_path.startswith(("runs", "health", "docs", "openapi.json", "redoc")):
                raise HTTPException(status_code=404, detail="Not found")
            candidate = static_root / full_path
            if candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(index_file)

    return application


app = create_app()
