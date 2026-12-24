"""Reads the code of a person without running it, and says what is wrong and where."""

import ast
from dataclasses import dataclass

from src.simulation.rules import (
    ALLOWED_DUNDERS,
    ALLOWED_MODULES,
    ENTRY,
    FORBIDDEN_NAMES,
    MAX_CODE_LENGTH,
)

MAX_PROBLEMS = 50


@dataclass(frozen=True)
class Problem:
    code: str
    """Which rule. The app has a text for each one, in each language"""
    message: str
    line: int = 1
    column: int = 1
    end_line: int = 1
    end_column: int = 1
    name: str | None = None
    """What the problem is about, such as the module that can't be used"""


def check(code: str) -> list[Problem]:
    if len(code) > MAX_CODE_LENGTH:
        return [
            Problem("too-long", f"It can have up to {MAX_CODE_LENGTH} characters.")
        ]
    try:
        tree = ast.parse(code)
    except SyntaxError as error:
        line, column = error.lineno or 1, error.offset or 1
        return [
            Problem(
                "syntax",
                (error.msg or "Invalid syntax")[:200],
                line,
                max(column, 1),
                error.end_lineno or line,
                max(error.end_offset or column, 1),
            )
        ]
    except (ValueError, RecursionError, MemoryError):
        return [Problem("syntax", "This is too complex, or isn't text.")]

    problems = [problem for node in ast.walk(tree) for problem in _problems_of(node)]
    problems.sort(key=lambda problem: (problem.line, problem.column))
    return ([] if _has_entry(tree) else [_no_entry()]) + problems[:MAX_PROBLEMS]


def _has_entry(tree: ast.Module) -> bool:
    return any(
        isinstance(node, ast.FunctionDef)
        and node.name == ENTRY
        and _takes_one_argument(node.args)
        for node in tree.body
    )


def _takes_one_argument(arguments: ast.arguments) -> bool:
    positional = len(arguments.posonlyargs) + len(arguments.args)
    required = positional - len(arguments.defaults)
    only_by_name = any(default is None for default in arguments.kw_defaults)
    return (
        required <= 1
        and not only_by_name
        and (positional >= 1 or arguments.vararg is not None)
    )


def _no_entry() -> Problem:
    return Problem(
        "entry",
        f"It needs a function `def {ENTRY}(parameters):`, which runs in every step.",
        name=ENTRY,
    )


def _problems_of(node: ast.AST):
    if isinstance(node, ast.Import):
        for alias in node.names:
            yield from _check_module(node, alias.name)
    elif isinstance(node, ast.ImportFrom):
        yield from _check_module(node, "." if node.level else node.module or "")
        for alias in node.names:
            yield from _check_name(node, alias.name)
    elif isinstance(node, ast.Name):
        yield from _check_name(node, node.id)
    elif isinstance(node, ast.Attribute):
        yield from _check_dunder(node, node.attr)
    elif isinstance(node, (ast.AsyncFunctionDef, ast.Await)):
        yield _problem(node, "async", "Asynchronous code can't be used here.")


def _check_module(node: ast.AST, module: str):
    if module.split(".")[0] not in ALLOWED_MODULES:
        yield _problem(node, "import", f"The module {module} can't be used.", module)


def _check_name(node: ast.AST, name: str):
    if name in FORBIDDEN_NAMES:
        yield _problem(node, "name", f"{name} can't be used.", name)
    else:
        yield from _check_dunder(node, name)


def _check_dunder(node: ast.AST, name: str):
    if name.startswith("__") and name.endswith("__") and name not in ALLOWED_DUNDERS:
        yield _problem(node, "name", f"{name} can't be used.", name)


def _problem(node: ast.AST, code: str, message: str, name: str | None = None):
    return Problem(
        code,
        message[:300],
        node.lineno,
        node.col_offset + 1,
        node.end_lineno or node.lineno,
        (node.end_col_offset or node.col_offset) + 1,
        name[:100] if name else None,
    )
