"""A tiny, safe expression language for gates / feasibility / bonus rules.

Allowed: variables C1..C8, string literals, tuples/lists/sets of string literals,
``==``, ``!=``, ``in``, ``not in``, ``and``, ``or``, ``not`` and parentheses.
Parsed with :mod:`ast` against a whitelist -- ``eval`` is never used.
"""

from __future__ import annotations

import ast
from collections.abc import Mapping
from functools import lru_cache

from .schema import CONDITIONS


class ExprError(ValueError):
    pass


_ALLOWED = (
    ast.Expression,
    ast.BoolOp,
    ast.And,
    ast.Or,
    ast.UnaryOp,
    ast.Not,
    ast.Compare,
    ast.Eq,
    ast.NotEq,
    ast.In,
    ast.NotIn,
    ast.Name,
    ast.Load,
    ast.Constant,
    ast.Tuple,
    ast.List,
    ast.Set,
)


@lru_cache(maxsize=512)
def compile_expr(src: str) -> ast.Expression:
    try:
        tree = ast.parse(src, mode="eval")
    except SyntaxError as e:  # pragma: no cover - message passthrough
        raise ExprError(f"syntax error in {src!r}: {e.msg}") from e
    for node in ast.walk(tree):
        if not isinstance(node, _ALLOWED):
            raise ExprError(f"disallowed syntax {type(node).__name__} in {src!r}")
        if isinstance(node, ast.Name) and node.id not in CONDITIONS:
            raise ExprError(f"unknown variable {node.id!r} in {src!r}")
        if isinstance(node, ast.Constant) and not isinstance(node.value, str):
            raise ExprError(f"only string literals are allowed in {src!r}")
    return tree


def _ev(node: ast.AST, env: Mapping[str, str]) -> object:
    if isinstance(node, ast.Expression):
        return _ev(node.body, env)
    if isinstance(node, ast.BoolOp):
        vals = (_ev(v, env) for v in node.values)
        return all(vals) if isinstance(node.op, ast.And) else any(vals)
    if isinstance(node, ast.UnaryOp):
        return not _ev(node.operand, env)
    if isinstance(node, ast.Compare):
        left = _ev(node.left, env)
        for op, comp in zip(node.ops, node.comparators, strict=True):
            right = _ev(comp, env)
            ok = {
                ast.Eq: lambda a, b: a == b,
                ast.NotEq: lambda a, b: a != b,
                ast.In: lambda a, b: a in b,
                ast.NotIn: lambda a, b: a not in b,
            }[type(op)](left, right)
            if not ok:
                return False
            left = right
        return True
    if isinstance(node, ast.Name):
        return env.get(node.id)
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Tuple | ast.List | ast.Set):
        return tuple(_ev(e, env) for e in node.elts)
    raise ExprError(f"cannot evaluate {type(node).__name__}")  # pragma: no cover


def evaluate(src: str, env: Mapping[str, str]) -> bool:
    """Evaluate a rule expression against condition answers (missing vars are ``None``)."""
    return bool(_ev(compile_expr(src), env))
