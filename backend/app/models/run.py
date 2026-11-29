"""SQLAlchemy ORM models for persisted SandboxAgent runs and attempts."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.db import Base


class RunORM(Base):
    """Persisted top-level execution run."""

    __tablename__ = "runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    task: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    model: Mapped[str] = mapped_column(String(128), nullable=False)
    max_retries: Mapped[int] = mapped_column(Integer, nullable=False, default=4)
    total_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    total_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_cost_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    duration_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    plan_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    acceptance_criteria_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    final_code: Mapped[str] = mapped_column(Text, nullable=False, default="")
    final_tests: Mapped[str] = mapped_column(Text, nullable=False, default="")
    final_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        index=True,
    )

    attempts: Mapped[list[AttemptORM]] = relationship(
        back_populates="run",
        cascade="all, delete-orphan",
        order_by="AttemptORM.attempt",
    )


class AttemptORM(Base):
    """Persisted code generation + sandbox execution + critic record."""

    __tablename__ = "attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    attempt: Mapped[int] = mapped_column(Integer, nullable=False)
    code: Mapped[str] = mapped_column(Text, nullable=False)
    tests: Mapped[str] = mapped_column(Text, nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    exit_code: Mapped[int] = mapped_column(Integer, nullable=False)
    stdout: Mapped[str] = mapped_column(Text, nullable=False, default="")
    stderr: Mapped[str] = mapped_column(Text, nullable=False, default="")
    duration_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    timed_out: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    truncated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    error_category: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    ast_warnings_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    critic_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    strategy_changed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    run: Mapped[RunORM] = relationship(back_populates="attempts")
