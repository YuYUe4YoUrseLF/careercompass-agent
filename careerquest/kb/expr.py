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


MAX_LEN = 300


@lru_cache(maxsize=512)
def compile_expr(src: str) -> ast.Expression:
    if not isinstance(src, str) or len(src) > MAX_LEN:
        raise ExprError(f"expression must be a string of at most {MAX_LEN} characters")
    try:
        tree = ast.parse(src, mode="eval")
    except (SyntaxError, RecursionError, MemoryError, ValueError) as e:
        raise ExprError(f"cannot parse {src!r}: {e}") from e
    if not isinstance(tree.body, ast.Compare | ast.BoolOp | ast.UnaryOp):
        raise ExprError(f"expression must be a comparison or boolean combination, got {src!r}")
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare):
            for op, comp in zip(node.ops, node.comparators, strict=True):
                if isinstance(op, ast.In | ast.NotIn) and not isinstance(
                    comp, ast.Tuple | ast.List | ast.Set
                ):
                    raise ExprError(f"right side of 'in' must be a tuple/list/set literal in {src!r}")
                if isinstance(op, ast.Eq | ast.NotEq) and not (
                    isinstance(node.left, ast.Name) and isinstance(comp, ast.Constant)
                ):
                    raise ExprError(f"'==' / '!=' must compare a variable with a string literal in {src!r}")
            if len(node.ops) != 1 or not isinstance(node.left, ast.Name):
                raise ExprError(f"comparisons must look like `C1 == 'x'` or `C1 in ('x', 'y')` in {src!r}")
        if isinstance(node, ast.BoolOp | ast.UnaryOp):
            operands = node.values if isinstance(node, ast.BoolOp) else [node.operand]
            for o in operands:
                if not isinstance(o, ast.Compare | ast.BoolOp | ast.UnaryOp):
                    raise ExprError(f"boolean operands must be comparisons in {src!r}")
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


def referenced_values(src: str) -> list[tuple[str, str]]:
    """All (variable, literal) pairs compared in an expression -- used to validate option values."""
    out: list[tuple[str, str]] = []
    for node in ast.walk(compile_expr(src)):
        if isinstance(node, ast.Compare) and isinstance(node.left, ast.Name):
            for comp in node.comparators:
                lits = comp.elts if isinstance(comp, ast.Tuple | ast.List | ast.Set) else [comp]
                out.extend((node.left.id, c.value) for c in lits if isinstance(c, ast.Constant))
    return out
