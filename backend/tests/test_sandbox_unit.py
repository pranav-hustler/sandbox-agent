"""Unit tests for DockerSandboxRunner using a mocked Docker SDK client."""

from __future__ import annotations

import base64
import io
import tarfile
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest
from docker.errors import DockerException

from app.sandbox.runner import MAX_OUTPUT_BYTES, DockerSandboxRunner, SandboxConfig, run


def _make_mock_client(
    exit_code: int = 0,
    stdout: bytes = b"1 passed in 0.01s\n",
    stderr: bytes = b"",
    exec_delay: float = 0.0,
    exec_side_effect: Exception | None = None,
) -> tuple[MagicMock, MagicMock]:
    container = MagicMock()
    captured: dict[str, Any] = {}

    def _exec_run(**kwargs: Any) -> SimpleNamespace:
        env = kwargs.get("environment") or {}
        if "SANDBOX_TAR_B64" in env:
            captured["archive_bytes"] = base64.b64decode(env["SANDBOX_TAR_B64"])
            return SimpleNamespace(exit_code=0, output=(b"", b""))
        if exec_delay > 0:
            time.sleep(exec_delay)
        if exec_side_effect is not None:
            raise exec_side_effect
        captured["exec_kwargs"] = kwargs
        return SimpleNamespace(exit_code=exit_code, output=(stdout, stderr))

    container.exec_run.side_effect = _exec_run
    container.captured = captured

    client = MagicMock()
    client.containers.create.return_value = container
    return client, container


def test_container_created_with_hardened_security_controls() -> None:
    client, container = _make_mock_client()
    result = run(
        "def add(a, b):\n    return a + b\n",
        "def test_add():\n    assert True\n",
        client=client,
    )

    assert result.passed is True
    assert result.exit_code == 0
    assert result.error_category == "passed"

    create_kwargs = client.containers.create.call_args.kwargs
    assert create_kwargs["network_mode"] == "none"
    assert create_kwargs["mem_limit"] == "256m"
    assert create_kwargs["memswap_limit"] == "256m"
    assert create_kwargs["nano_cpus"] == 500_000_000
    assert create_kwargs["pids_limit"] == 64
    assert create_kwargs["read_only"] is True
    assert create_kwargs["tmpfs"] == {
        "/workspace": "rw,nosuid,nodev,noexec,size=64m,uid=1000,gid=1000"
    }
    assert create_kwargs["user"] == "1000:1000"
    assert create_kwargs["cap_drop"] == ["ALL"]
    assert create_kwargs["security_opt"] == ["no-new-privileges:true"]

    container.start.assert_called_once()
    container.kill.assert_called()
    container.remove.assert_called_once_with(force=True)


def test_code_and_tests_injected_via_tar_stream() -> None:
    client, container = _make_mock_client()
    code = "def mul(x: int, y: int) -> int:\n    return x * y\n"
    tests = "from solution import mul\n\ndef test_mul():\n    assert mul(3, 4) == 12\n"

    run(code, tests, client=client)

    tar_bytes: bytes = container.captured["archive_bytes"]
    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r") as tar:
        names = set(tar.getnames())
        assert names == {"solution.py", "test_solution.py"}
        sol_file = tar.extractfile("solution.py")
        test_file = tar.extractfile("test_solution.py")
        assert sol_file is not None and sol_file.read().decode("utf-8") == code
        assert test_file is not None and test_file.read().decode("utf-8") == tests


def test_failed_assertion_sets_error_category() -> None:
    client, _ = _make_mock_client(
        exit_code=1,
        stdout=b"FAILED test_solution.py::test_add - AssertionError: assert 3 == 4\n",
        stderr=b"",
    )
    result = run("def add(a, b): return a + b", "def test_add(): assert False", client=client)

    assert result.passed is False
    assert result.exit_code == 1
    assert result.error_category == "assertion_error"


def test_oom_exit_code_137_classified_as_oom() -> None:
    client, _ = _make_mock_client(exit_code=137, stdout=b"", stderr=b"Killed")
    result = run("x = bytearray(10**9)", "def test_x(): pass", client=client)

    assert result.passed is False
    assert result.exit_code == 137
    assert result.error_category == "oom"


def test_timeout_kills_and_removes_container() -> None:
    client, container = _make_mock_client(exec_delay=1.5)
    result = run("while True: pass", "def test_loop(): pass", timeout=1, client=client)

    assert result.passed is False
    assert result.timed_out is True
    assert result.exit_code == 124
    assert result.error_category == "timeout"
    container.kill.assert_called()
    container.remove.assert_called_once_with(force=True)


def test_output_truncated_to_20kb_limit() -> None:
    huge_stdout = b"A" * (30 * 1024)
    huge_stderr = b"B" * (15 * 1024)
    client, _ = _make_mock_client(exit_code=1, stdout=huge_stdout, stderr=huge_stderr)

    result = run("print('hi')", "def test_hi(): assert False", client=client)

    assert result.truncated is True
    total_bytes = len(result.stdout.encode("utf-8")) + len(result.stderr.encode("utf-8"))
    assert total_bytes <= MAX_OUTPUT_BYTES
    assert "[TRUNCATED]" in result.stdout
    assert "[TRUNCATED]" in result.stderr


def test_container_cleaned_up_on_docker_exception() -> None:
    client, container = _make_mock_client(exec_side_effect=DockerException("daemon hiccup"))
    runner = DockerSandboxRunner(client=client, config=SandboxConfig())

    result = runner.run("x = 1", "def test_x(): assert True")

    assert result.passed is False
    assert result.error_category == "sandbox_error"
    assert "daemon hiccup" in result.stderr
    container.remove.assert_called_once_with(force=True)


def test_invalid_timeout_raises_value_error() -> None:
    client, _ = _make_mock_client()
    with pytest.raises(ValueError, match="positive integer"):
        run("x = 1", "def test_x(): pass", timeout=0, client=client)
