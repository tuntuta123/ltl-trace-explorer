"""Immutable syntax tree for propositional linear temporal logic (LTL)."""

from __future__ import annotations

from dataclasses import dataclass


class Formula:
    """Base type for supported LTL formula nodes."""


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
