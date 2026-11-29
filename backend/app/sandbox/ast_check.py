"""Static AST pre-check guardrail for generated code.

Flags potentially dangerous patterns (os.system, subprocess, socket, eval/exec,
ctypes, dynamic __import__) as structured warnings prior to execution. The Docker
sandbox remains the true enforcement boundary.
"""

from __future__ import annotations

import ast
from typing import Literal

from pydantic import BaseModel, Field

_DANGEROUS_MODULES = frozenset({"subprocess", "socket", "ctypes"})
_DANGEROUS_OS_ATTRS = frozenset(
    {
        "system",
        "popen",
        "fork",
        "forkpty",
        "kill",
        "killpg",
        "execl",
        "execle",
        "execlp",
        "execlpe",
        "execv",
        "execve",
        "execvp",
        "execvpe",
        "spawnl",
        "spawnle",
        "spawnlp",
        "spawnlpe",
        "spawnv",
        "spawnve",
        "spawnvp",
        "spawnvpe",
    }
)
_DYNAMIC_EXEC_BUILTINS = frozenset({"eval", "exec", "__import__"})


class ASTWarning(BaseModel):
    """Structured static-analysis warning emitted by the AST pre-check."""

    rule: str = Field(..., description="Short identifier for the triggered rule.")
    message: str = Field(..., description="Human-readable warning description.")
    line: int = Field(..., ge=1, description="1-based source line number.")
    severity: Literal["warning", "high"] = "warning"


class _SafetyVisitor(ast.NodeVisitor):
    """AST visitor that collects warnings without halting on first match."""

    def __init__(self) -> None:
        self.warnings: list[ASTWarning] = []
        self._aliased_modules: dict[str, str] = {}

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            root_pkg = alias.name.split(".")[0]
            bound_name = alias.asname or root_pkg
            self._aliased_modules[bound_name] = root_pkg
            if root_pkg in _DANGEROUS_MODULES:
                self.warnings.append(
                    ASTWarning(
                        rule=f"import_{root_pkg}",
                        message=f"Import of '{alias.name}' flagged by static pre-check.",
                        line=node.lineno,
                        severity="high" if root_pkg in {"subprocess", "socket"} else "warning",
                    )
                )
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        if node.module:
            root_pkg = node.module.split(".")[0]
            if root_pkg in _DANGEROUS_MODULES:
                self.warnings.append(
                    ASTWarning(
                        rule=f"import_{root_pkg}",
                        message=f"Import from '{node.module}' flagged by static pre-check.",
                        line=node.lineno,
                        severity="high" if root_pkg in {"subprocess", "socket"} else "warning",
                    )
                )
            elif root_pkg == "os":
                for alias in node.names:
                    if alias.name in _DANGEROUS_OS_ATTRS:
                        self.warnings.append(
                            ASTWarning(
                                rule=f"os_{alias.name}",
                                message=(
                                    f"Import of 'os.{alias.name}' flagged by static pre-check."
                                ),
                                line=node.lineno,
                                severity="high",
                            )
                        )
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        if isinstance(node.func, ast.Name):
            self._check_builtin_call(node.func.id, node)
        elif isinstance(node.func, ast.Attribute):
            self._check_attribute_call(node.func, node)
        self.generic_visit(node)

    def _check_builtin_call(self, func_name: str, node: ast.Call) -> None:
        if func_name not in _DYNAMIC_EXEC_BUILTINS:
            return
        if func_name in {"eval", "exec"} and node.args and isinstance(node.args[0], ast.Constant):
            message = f"Call to '{func_name}' with constant input flagged by static pre-check."
            severity: Literal["warning", "high"] = "warning"
        else:
            message = f"Dynamic call to '{func_name}' flagged by static pre-check."
            severity = "high"
        self.warnings.append(
            ASTWarning(
                rule=f"builtin_{func_name}",
                message=message,
                line=node.lineno,
                severity=severity,
            )
        )

    def _check_attribute_call(self, attr: ast.Attribute, node: ast.Call) -> None:
        if not isinstance(attr.value, ast.Name):
            return
        target_mod = self._aliased_modules.get(attr.value.id, attr.value.id)
        if target_mod == "os" and attr.attr in _DANGEROUS_OS_ATTRS:
            self.warnings.append(
                ASTWarning(
                    rule=f"os_{attr.attr}",
                    message=f"Call to 'os.{attr.attr}' flagged by static pre-check.",
                    line=node.lineno,
                    severity="high",
                )
            )
        elif target_mod in _DANGEROUS_MODULES:
            self.warnings.append(
                ASTWarning(
                    rule=f"call_{target_mod}",
                    message=f"Call to '{target_mod}.{attr.attr}' flagged by static pre-check.",
                    line=node.lineno,
                    severity="high",
                )
            )


def check_code_safety(code: str) -> list[ASTWarning]:
    """Inspect Python source code with AST and return non-blocking safety warnings.

    Args:
        code: Python source string to analyze.

    Returns:
        A list of ASTWarning objects. Syntax errors yield a single warning rather than raising.
    """
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return [
            ASTWarning(
                rule="syntax_error",
                message=f"Source failed to parse during static check: {exc.msg}",
                line=max(exc.lineno or 1, 1),
                severity="warning",
            )
        ]

    visitor = _SafetyVisitor()
    visitor.visit(tree)
    return visitor.warnings
