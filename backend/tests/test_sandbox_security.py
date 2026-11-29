"""Integration & security tests against a real Docker daemon.

Skipped automatically when Docker is unavailable in the current environment.
"""

from __future__ import annotations

import pytest

from app.sandbox.runner import is_docker_available, run

pytestmark = pytest.mark.skipif(
    not is_docker_available(),
    reason="Docker daemon is not available in this environment",
)


def test_happy_path_execution_passes() -> None:
    code = "def add(a: int, b: int) -> int:\n    return a + b\n"
    tests = "from solution import add\n\ndef test_add():\n    assert add(2, 3) == 5\n"
    result = run(code, tests, timeout=10)
    assert result.passed is True
    assert result.exit_code == 0
    assert result.timed_out is False


def test_blocks_network_access_attempts() -> None:
    code = (
        "import socket\n\n"
        "def try_connect() -> None:\n"
        "    socket.create_connection(('1.1.1.1', 80), timeout=2)\n"
    )
    tests = (
        "import pytest\n"
        "from solution import try_connect\n\n"
        "def test_network_blocked():\n"
        "    with pytest.raises(OSError):\n"
        "        try_connect()\n"
    )
    result = run(code, tests, timeout=10)
    assert result.passed is True


def test_contains_fork_bomb_with_pids_limit() -> None:
    code = (
        "import os\n"
        "import time\n\n"
        "def fork_bomb() -> None:\n"
        "    while True:\n"
        "        if os.fork() == 0:\n"
        "            time.sleep(2)\n"
    )
    tests = (
        "import pytest\n"
        "from solution import fork_bomb\n\n"
        "def test_fork_bomb_contained():\n"
        "    with pytest.raises(OSError):\n"
        "        fork_bomb()\n"
    )
    result = run(code, tests, timeout=10)
    assert result.timed_out is False
    assert result.passed is True


def test_kills_infinite_loop_on_hard_timeout() -> None:
    code = "def hang() -> None:\n    while True:\n        pass\n"
    tests = "from solution import hang\n\ndef test_hang():\n    hang()\n"
    result = run(code, tests, timeout=2)
    assert result.passed is False
    assert result.timed_out is True
    assert result.error_category == "timeout"


def test_contains_memory_bomb() -> None:
    code = (
        "def allocate_too_much() -> int:\n"
        "    buf = bytearray(512 * 1024 * 1024)\n"
        "    return len(buf)\n"
    )
    tests = (
        "from solution import allocate_too_much\n\n"
        "def test_oom():\n"
        "    assert allocate_too_much() > 0\n"
    )
    result = run(code, tests, timeout=10)
    assert result.passed is False
    assert result.error_category in {"oom", "runtime_error"}


def test_blocks_writing_outside_workspace() -> None:
    code = (
        "def write_outside(path: str) -> None:\n"
        "    with open(path, 'w') as fh:\n"
        "        fh.write('pwned')\n"
    )
    tests = (
        "import pytest\n"
        "from solution import write_outside\n\n"
        "def test_readonly_rootfs():\n"
        "    with pytest.raises(OSError):\n"
        "        write_outside('/tmp/pwned.txt')\n"
        "    with pytest.raises(OSError):\n"
        "        write_outside('/etc/pwned.txt')\n"
    )
    result = run(code, tests, timeout=10)
    assert result.passed is True


def test_blocks_reading_host_files() -> None:
    code = (
        "def read_secret(path: str) -> str:\n"
        "    with open(path, 'r') as fh:\n"
        "        return fh.read()\n"
    )
    tests = (
        "import pytest\n"
        "from solution import read_secret\n\n"
        "def test_host_files_inaccessible():\n"
        "    with pytest.raises((PermissionError, FileNotFoundError)):\n"
        "        read_secret('/etc/shadow')\n"
    )
    result = run(code, tests, timeout=10)
    assert result.passed is True
