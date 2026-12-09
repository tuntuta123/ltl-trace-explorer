"""Immutable syntax tree for propositional linear temporal logic (LTL)."""

from __future__ import annotations

from dataclasses import dataclass


class Formula:
    """Base type for supported LTL formula nodes."""

    def __str__(self) -> str:
        return format_formula(self)


@dataclass(frozen=True)
class BoolConst(Formula):
    value: bool


@dataclass(frozen=True)
class Atom(Formula):
    name: str


@dataclass(frozen=True)
class Not(Formula):
    child: Formula


@dataclass(frozen=True)
class And(Formula):
    left: Formula
    right: Formula


@dataclass(frozen=True)
class Or(Formula):
    left: Formula
    right: Formula


@dataclass(frozen=True)
class Implies(Formula):
    left: Formula
    right: Formula


@dataclass(frozen=True)
class Next(Formula):
    child: Formula


@dataclass(frozen=True)
class Eventually(Formula):
    child: Formula


@dataclass(frozen=True)
class Globally(Formula):
    child: Formula


@dataclass(frozen=True)
class Until(Formula):
    left: Formula
    right: Formula


def atomic_propositions(formula: Formula) -> frozenset[str]:
    """Return the proposition names occurring in a formula."""
    if isinstance(formula, Atom):
        return frozenset((formula.name,))
    if isinstance(formula, BoolConst):
        return frozenset()
    if isinstance(formula, (Not, Next, Eventually, Globally)):
        return atomic_propositions(formula.child)
    if isinstance(formula, (And, Or, Implies, Until)):
        return atomic_propositions(formula.left) | atomic_propositions(formula.right)
    raise TypeError(f"unsupported formula node: {type(formula).__name__}")


# Binding strength used by the parser, from weakest to strongest.
_IMPLIES, _OR, _AND, _UNTIL, _UNARY, _ATOMIC = range(1, 7)


def _level(formula: Formula) -> int:
    if isinstance(formula, Implies):
        return _IMPLIES
    if isinstance(formula, Or):
        return _OR
    if isinstance(formula, And):
        return _AND
    if isinstance(formula, Until):
        return _UNTIL
    if isinstance(formula, (Not, Next, Eventually, Globally)):
        return _UNARY
    return _ATOMIC


def format_formula(formula: Formula) -> str:
    """Render a formula in the parser's concrete syntax with minimal parentheses.

    The output parses back to an equal formula: ``parse_formula(str(f)) == f``.
    """
    if isinstance(formula, Atom):
        return formula.name
    if isinstance(formula, BoolConst):
        return "true" if formula.value else "false"
    if isinstance(formula, (Not, Next, Eventually, Globally)):
        op = {Not: "!", Next: "X", Eventually: "F", Globally: "G"}[type(formula)]
        child = format_formula(formula.child)
        if _level(formula.child) < _UNARY:
            return f"{op}({child})"
        return f"{op}{child}" if op == "!" else f"{op} {child}"
    if isinstance(formula, (And, Or, Implies, Until)):
        op = {And: "&", Or: "|", Implies: "->", Until: "U"}[type(formula)]
        level = _level(formula)
        right_assoc = isinstance(formula, (Implies, Until))
        left, right = format_formula(formula.left), format_formula(formula.right)
        left_level, right_level = _level(formula.left), _level(formula.right)
        if left_level < level or (right_assoc and left_level == level):
            left = f"({left})"
        if right_level < level or (not right_assoc and right_level == level):
            right = f"({right})"
        return f"{left} {op} {right}"
    raise TypeError(f"unsupported formula node: {type(formula).__name__}")


def subformulas(formula: Formula) -> tuple[Formula, ...]:
    """Return each distinct subformula once, children before parents (root last)."""
    seen: dict[Formula, None] = {}

    def visit(node: Formula) -> None:
        if node in seen:
            return
        if isinstance(node, (Not, Next, Eventually, Globally)):
            visit(node.child)
        elif isinstance(node, (And, Or, Implies, Until)):
            visit(node.left)
            visit(node.right)
        elif not isinstance(node, (Atom, BoolConst)):
            raise TypeError(f"unsupported formula node: {type(node).__name__}")
        seen[node] = None

    visit(formula)
    return tuple(seen)
