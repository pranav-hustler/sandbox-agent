"""Ephemeral, locked-down Docker sandbox runner.

Executes generated Python code and pytest tests inside an isolated container with
no network, strict CPU/memory/PID quotas, a read-only root filesystem, a small
writable tmpfs at /workspace, dropped Linux capabilities, no-new-privileges,
hard timeout enforcement, and bounded output truncation.
"""

from __future__ import annotations

import base64
import contextlib
import io
import logging
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Literal

import docker
from docker.errors import APIError, DockerException, NotFound
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

MAX_OUTPUT_BYTES = 20 * 1024
DEFAULT_TIMEOUT_SECONDS = 10
_TRUNCATION_MARKER = "\n...[TRUNCATED]"

ErrorCategory = Literal[
    "passed",
    "timeout",
    "oom",
    "syntax_error",
    "assertion_error",
    "runtime_error",
    "sandbox_error",
]


class SandboxConfig(BaseModel):
    """Configuration for ephemeral Docker sandbox containers."""

    image: str = Field(default="sandbox-agent-runner:latest")
    mem_limit: str = Field(default="256m")
    memswap_limit: str = Field(default="256m")
    nano_cpus: int = Field(default=500_000_000, ge=100_000_000)
    pids_limit: int = Field(default=64, ge=8)
    tmpfs_size: str = Field(default="64m")
    user: str = Field(default="1000:1000")
    max_output_bytes: int = Field(default=MAX_OUTPUT_BYTES, ge=1024)
    default_timeout: int = Field(default=DEFAULT_TIMEOUT_SECONDS, ge=1, le=120)


class ExecutionResult(BaseModel):
    """Structured result returned from a sandbox execution."""

    passed: bool
    exit_code: int
    stdout: str
    stderr: str
    duration_ms: float = Field(..., ge=0.0)
    timed_out: bool = False
    truncated: bool = False
    error_category: ErrorCategory


def _build_tar_stream(files: dict[str, str]) -> bytes:
    """Serialize in-memory source files into a tar archive without shell interpolation."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for filename, content in files.items():
            encoded = content.encode("utf-8")
            info = tarfile.TarInfo(name=filename)
            info.size = len(encoded)
            info.mode = 0o644
            tar.addfile(info, io.BytesIO(encoded))
    return buf.getvalue()


def _truncate_text(text: str, max_bytes: int) -> tuple[str, bool]:
    """Truncate UTF-8 text to fit within max_bytes including a truncation marker."""
    encoded = text.encode("utf-8", errors="replace")
    if len(encoded) <= max_bytes:
        return text, False
    marker_bytes = _TRUNCATION_MARKER.encode("utf-8")
    keep = max(max_bytes - len(marker_bytes), 0)
    trimmed = encoded[:keep].decode("utf-8", errors="ignore")
    return f"{trimmed}{_TRUNCATION_MARKER}", True


def _truncate_output(stdout: str, stderr: str, max_bytes: int) -> tuple[str, str, bool]:
    """Enforce a combined byte ceiling across stdout and stderr."""
    out_bytes = stdout.encode("utf-8", errors="replace")
    err_bytes = stderr.encode("utf-8", errors="replace")
    total = len(out_bytes) + len(err_bytes)
    if total <= max_bytes:
        return stdout, stderr, False

    half = max_bytes // 2
    if len(out_bytes) <= half:
        out_budget = len(out_bytes)
        err_budget = max_bytes - out_budget
    elif len(err_bytes) <= half:
        err_budget = len(err_bytes)
        out_budget = max_bytes - err_budget
    else:
        out_budget = half
        err_budget = max_bytes - out_budget

    trimmed_out, out_trunc = _truncate_text(stdout, out_budget)
    trimmed_err, err_trunc = _truncate_text(stderr, err_budget)
    return trimmed_out, trimmed_err, out_trunc or err_trunc


def _decode_stream(raw: Any) -> str:
    """Safely decode raw container output bytes to UTF-8 text."""
    if raw is None:
        return ""
    if isinstance(raw, bytes):
        return raw.decode("utf-8", errors="replace")
    return str(raw)


def _classify_error(exit_code: int, stdout: str, stderr: str, timed_out: bool) -> ErrorCategory:
    """Map execution exit status and output into a normalized error category."""
    if timed_out:
        return "timeout"
    if exit_code == 0:
        return "passed"
    if exit_code == 137:
        return "oom"

    combined = f"{stdout}\n{stderr}"
    if "MemoryError" in combined:
        return "oom"
    if "SyntaxError" in combined or "IndentationError" in combined:
        return "syntax_error"
    if "AssertionError" in combined or "FAILED" in combined:
        return "assertion_error"
    return "runtime_error"


def is_docker_available(client: Any | None = None) -> bool:
    """Return True if a Docker daemon is reachable and responsive."""
    try:
        docker_client = client or docker.from_env()
        return bool(docker_client.ping())
    except Exception:
        return False


class DockerSandboxRunner:
    """Runs Python code and pytest tests inside locked-down ephemeral Docker containers."""

    def __init__(self, client: Any | None = None, config: SandboxConfig | None = None) -> None:
        self._client = client
        self.config = config or SandboxConfig()

    def _get_client(self) -> Any:
        if self._client is None:
            self._client = docker.from_env()
        return self._client

    def _container_kwargs(self, timeout: int) -> dict[str, Any]:
        """Build hardened container creation kwargs."""
        uid, _, gid = self.config.user.partition(":")
        uid_gid_opts = f",uid={uid},gid={gid or uid}" if uid.isdigit() else ""
        return {
            "image": self.config.image,
            "command": ["sleep", str(timeout + 5)],
            "working_dir": "/workspace",
            "network_mode": "none",
            "mem_limit": self.config.mem_limit,
            "memswap_limit": self.config.memswap_limit,
            "nano_cpus": self.config.nano_cpus,
            "pids_limit": self.config.pids_limit,
            "read_only": True,
            "tmpfs": {
                "/workspace": f"rw,nosuid,nodev,noexec,size={self.config.tmpfs_size}{uid_gid_opts}"
            },
            "user": self.config.user,
            "cap_drop": ["ALL"],
            "security_opt": ["no-new-privileges:true"],
            "environment": {
                "PYTHONDONTWRITEBYTECODE": "1",
                "HOME": "/workspace",
                "TMPDIR": "/workspace",
                "PYTHONPATH": "/workspace",
            },
            "detach": True,
        }

    def run(self, code: str, tests: str, timeout: int | None = None) -> ExecutionResult:
        """Execute code and pytest tests in a fresh ephemeral container.

        Args:
            code: Python solution source written to /workspace/solution.py.
            tests: Pytest test suite written to /workspace/test_solution.py.
            timeout: Hard execution timeout in seconds (defaults to config.default_timeout).

        Returns:
            ExecutionResult containing pass status, exit code, truncated streams, and timing.
        """
        effective_timeout = timeout if timeout is not None else self.config.default_timeout
        if effective_timeout <= 0:
            raise ValueError("timeout must be a positive integer")

        started = time.monotonic()
        container: Any | None = None
        client = self._get_client()

        try:
            container = client.containers.create(**self._container_kwargs(effective_timeout))
            container.start()

            tar_bytes = _build_tar_stream({"solution.py": code, "test_solution.py": tests})
            self._inject_tar_into_workspace(container, tar_bytes)

            exec_result, timed_out = self._exec_with_timeout(container, effective_timeout)
            duration_ms = round((time.monotonic() - started) * 1000.0, 2)

            if timed_out:
                self._force_kill(container)
                raw_out, raw_err = self._extract_demuxed_output(exec_result)
                out, err, truncated = _truncate_output(
                    raw_out,
                    raw_err or f"Execution exceeded hard timeout of {effective_timeout}s.",
                    self.config.max_output_bytes,
                )
                return ExecutionResult(
                    passed=False,
                    exit_code=124,
                    stdout=out,
                    stderr=err,
                    duration_ms=duration_ms,
                    timed_out=True,
                    truncated=truncated,
                    error_category="timeout",
                )

            exit_code = int(getattr(exec_result, "exit_code", 1))
            raw_out, raw_err = self._extract_demuxed_output(exec_result)
            out, err, truncated = _truncate_output(
                raw_out,
                raw_err,
                self.config.max_output_bytes,
            )
            category = _classify_error(exit_code, out, err, timed_out=False)
            return ExecutionResult(
                passed=(exit_code == 0),
                exit_code=exit_code,
                stdout=out,
                stderr=err,
                duration_ms=duration_ms,
                timed_out=False,
                truncated=truncated,
                error_category=category,
            )

        except DockerException as exc:
            duration_ms = round((time.monotonic() - started) * 1000.0, 2)
            logger.exception("Docker sandbox failure")
            _, err, truncated = _truncate_output("", str(exc), self.config.max_output_bytes)
            return ExecutionResult(
                passed=False,
                exit_code=1,
                stdout="",
                stderr=err,
                duration_ms=duration_ms,
                timed_out=False,
                truncated=truncated,
                error_category="sandbox_error",
            )
        finally:
            if container is not None:
                self._cleanup_container(container)

    @staticmethod
    def _inject_tar_into_workspace(container: Any, tar_bytes: bytes) -> None:
        """Unpack an in-memory tar archive into /workspace tmpfs with read-only rootfs."""
        b64_tar = base64.b64encode(tar_bytes).decode("ascii")
        extract_script = (
            "import base64, io, os, tarfile; "
            "data = base64.b64decode(os.environ['SANDBOX_TAR_B64']); "
            "tarfile.open(fileobj=io.BytesIO(data), mode='r').extractall('/workspace')"
        )
        res = container.exec_run(
            cmd=["python", "-c", extract_script],
            workdir="/workspace",
            environment={"SANDBOX_TAR_B64": b64_tar},
            demux=True,
        )
        exit_code = int(getattr(res, "exit_code", 0) or 0)
        if exit_code != 0:
            out, err = DockerSandboxRunner._extract_demuxed_output(res)
            detail = (err or out).strip()
            raise DockerException(
                f"Failed to inject sandbox workspace files (exit {exit_code}): {detail}"
            )

    def _exec_with_timeout(self, container: Any, timeout: int) -> tuple[Any | None, bool]:
        """Run pytest inside the container and enforce a hard wall-clock timeout."""
        holder: dict[str, Any] = {}

        def _worker() -> None:
            try:
                holder["result"] = container.exec_run(
                    cmd=[
                        "python",
                        "-m",
                        "pytest",
                        "--tb=short",
                        "-q",
                        "-o",
                        "cache_dir=/workspace/.pytest_cache",
                        "/workspace/test_solution.py",
                    ],
                    workdir="/workspace",
                    demux=True,
                )
            except Exception as exc:  # pragma: no cover - defensive capture for killed container
                holder["error"] = exc

        thread = threading.Thread(target=_worker, daemon=True)
        thread.start()
        thread.join(timeout=float(timeout))
        if thread.is_alive():
            return holder.get("result"), True

        if "error" in holder and "result" not in holder:
            err = holder["error"]
            if isinstance(err, DockerException):
                raise err
            raise DockerException(str(err))
        return holder.get("result"), False

    @staticmethod
    def _extract_demuxed_output(exec_result: Any | None) -> tuple[str, str]:
        """Extract stdout and stderr strings from a docker-py ExecResult."""
        if exec_result is None:
            return "", ""
        output = getattr(exec_result, "output", None)
        if isinstance(output, tuple) and len(output) == 2:
            return _decode_stream(output[0]), _decode_stream(output[1])
        return _decode_stream(output), ""

    @staticmethod
    def _force_kill(container: Any) -> None:
        """Kill a running container, ignoring errors if it has already exited."""
        with contextlib.suppress(APIError, NotFound):
            container.kill()

    @staticmethod
    def _cleanup_container(container: Any) -> None:
        """Ensure ephemeral containers are always killed and removed."""
        with contextlib.suppress(APIError, NotFound):
            container.kill()
        with contextlib.suppress(APIError, NotFound):
            container.remove(force=True)


def run(
    code: str,
    tests: str,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
    *,
    client: Any | None = None,
    config: SandboxConfig | None = None,
) -> ExecutionResult:
    """Execute code and tests in an isolated Docker sandbox.

    Args:
        code: Python solution source code.
        tests: Pytest test suite source code.
        timeout: Maximum execution time in seconds.
        client: Optional docker.DockerClient instance (useful for dependency injection/tests).
        config: Optional SandboxConfig override.

    Returns:
        ExecutionResult describing execution outcome, outputs, timing, and error category.
    """
    runner = DockerSandboxRunner(client=client, config=config)
    return runner.run(code=code, tests=tests, timeout=timeout)


def run_restricted_subprocess(
    code: str,
    tests: str,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
    *,
    max_output_bytes: int = MAX_OUTPUT_BYTES,
) -> ExecutionResult:
    """Fallback isolated pytest subprocess runner when Docker daemon is unavailable on PaaS."""
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="sa_exec_") as tmpdir:
        work = Path(tmpdir)
        (work / "solution.py").write_text(code, encoding="utf-8")
        (work / "test_solution.py").write_text(tests, encoding="utf-8")
        env = {
            "PATH": "/usr/local/bin:/usr/bin:/bin",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONUNBUFFERED": "1",
            "HOME": tmpdir,
            "TMPDIR": tmpdir,
            "PYTHONPATH": tmpdir,
        }
        try:
            proc = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "pytest",
                    "--tb=short",
                    "-q",
                    "-o",
                    f"cache_dir={tmpdir}/.pytest_cache",
                    str(work / "test_solution.py"),
                ],
                cwd=tmpdir,
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            duration_ms = round((time.monotonic() - started) * 1000.0, 2)
            out, err, truncated = _truncate_output(proc.stdout, proc.stderr, max_output_bytes)
            category = _classify_error(proc.returncode, out, err, timed_out=False)
            return ExecutionResult(
                passed=(proc.returncode == 0),
                exit_code=proc.returncode,
                stdout=out,
                stderr=err,
                duration_ms=duration_ms,
                timed_out=False,
                truncated=truncated,
                error_category=category,
            )
        except subprocess.TimeoutExpired as exc:
            duration_ms = round((time.monotonic() - started) * 1000.0, 2)
            out_raw = _decode_stream(exc.stdout)
            err_raw = _decode_stream(exc.stderr) or f"Execution exceeded timeout of {timeout}s."
            out, err, truncated = _truncate_output(out_raw, err_raw, max_output_bytes)
            return ExecutionResult(
                passed=False,
                exit_code=124,
                stdout=out,
                stderr=err,
                duration_ms=duration_ms,
                timed_out=True,
                truncated=truncated,
                error_category="timeout",
            )


def run_auto(code: str, tests: str, timeout: int = DEFAULT_TIMEOUT_SECONDS) -> ExecutionResult:
    """Use Docker sandbox when available, falling back to restricted subprocess on PaaS."""
    if is_docker_available():
        return run(code, tests, timeout=timeout)
    return run_restricted_subprocess(code, tests, timeout=timeout)
