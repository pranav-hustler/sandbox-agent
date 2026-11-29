"""Unit tests for the static AST pre-check guardrail."""

from app.sandbox.ast_check import check_code_safety


def test_clean_code_has_no_warnings() -> None:
    code = (
        "def top_sales(rows: list[dict[str, int]]) -> list[dict[str, int]]:\n"
        "    return sorted(rows, key=lambda r: r['sales'], reverse=True)[:5]\n"
    )
    assert check_code_safety(code) == []


def test_flags_os_system_and_aliased_os() -> None:
    code = (
        "import os\n"
        "import os as operating_sys\n"
        "os.system('ls')\n"
        "operating_sys.popen('id')\n"
    )
    warnings = check_code_safety(code)
    rules = {w.rule for w in warnings}
    assert "os_system" in rules
    assert "os_popen" in rules


def test_flags_subprocess_and_socket_imports() -> None:
    code = (
        "import subprocess\n"
        "from socket import create_connection\n"
        "subprocess.run(['echo', 'hi'])\n"
    )
    warnings = check_code_safety(code)
    rules = {w.rule for w in warnings}
    assert "import_subprocess" in rules
    assert "import_socket" in rules
    assert "call_subprocess" in rules


def test_flags_dynamic_eval_and_exec() -> None:
    code = (
        "def run_expr(user_input: str) -> object:\n"
        "    return eval(user_input)\n"
    )
    warnings = check_code_safety(code)
    assert len(warnings) == 1
    assert warnings[0].rule == "builtin_eval"
    assert warnings[0].severity == "high"
    assert warnings[0].line == 2


def test_syntax_error_returns_warning_without_raising() -> None:
    warnings = check_code_safety("def broken(:\n    pass\n")
    assert len(warnings) == 1
    assert warnings[0].rule == "syntax_error"
