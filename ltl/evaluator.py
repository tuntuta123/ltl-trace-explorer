"""Linear-time LTL path evaluation on ultimately periodic infinite words.

For every subformula, compute one truth value at every represented position.
If N = len(prefix) + len(loop) and M is the number of AST nodes, time and
space are O(N*M). No infinite trace is materialized.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from .ast import (
    And, Atom, BoolConst, Eventually, Formula, Globally, Implies,
    Next, Not, Or, Until,
)
from .lasso import Lasso


@dataclass(frozen=True)
class EvaluationResult:
    satisfied: bool
    # formula nodes are immutable/hashable; values are indexed by lasso position
    values: Mapping[Formula, tuple[bool, ...]]

    def at(self, subformula: Formula, position: int) -> bool:
        return self.values[subformula][position]


def evaluate(formula: Formula, lasso: Lasso) -> EvaluationResult:
    """Return whether the infinite trace satisfies formula at position zero."""
    states = lasso.states
    n = len(states)
    loop_start = lasso.loop_start
    truth: dict[Formula, tuple[bool, ...]] = {}

    def visit(node: Formula) -> tuple[bool, ...]:
        if node in truth:
            return truth[node]

        if isinstance(node, Atom):
            result = tuple(node.name in state for state in states)
        elif isinstance(node, BoolConst):
            result = (node.value,) * n
        elif isinstance(node, Not):
            result = tuple(not v for v in visit(node.child))
        elif isinstance(node, And):
            left, right = visit(node.left), visit(node.right)
            result = tuple(a and b for a, b in zip(left, right))
        elif isinstance(node, Or):
            left, right = visit(node.left), visit(node.right)
            result = tuple(a or b for a, b in zip(left, right))
        elif isinstance(node, Implies):
            left, right = visit(node.left), visit(node.right)
            result = tuple((not a) or b for a, b in zip(left, right))
        elif isinstance(node, Next):
            child = visit(node.child)
            result = tuple(child[lasso.next_index(i)] for i in range(n))
        elif isinstance(node, Eventually):
            child = visit(node.child)
            values = [False] * n
            # any occurrence in the loop is reachable from every loop position
            loop_has_witness = any(child[loop_start:])
            for i in range(loop_start, n):
                values[i] = loop_has_witness
            for i in range(loop_start - 1, -1, -1):
                values[i] = child[i] or values[i + 1]
            result = tuple(values)
        elif isinstance(node, Globally):
            child = visit(node.child)
            values = [False] * n
            loop_always_holds = all(child[loop_start:])
            for i in range(loop_start, n):
                values[i] = loop_always_holds
            for i in range(loop_start - 1, -1, -1):
                values[i] = child[i] and values[i + 1]
            result = tuple(values)
        elif isinstance(node, Until):
            left, right = visit(node.left), visit(node.right)
            values = [False] * n
            # 'until' is a LEAST fixed point. If right never holds on the
            # repeating loop, then until is false at every loop position.
            loop_witness = next((i for i in range(loop_start, n) if right[i]), None)
            if loop_witness is not None:
                values[loop_witness] = True
                # propagate backwards around the cycle exactly once, starting
                # from the position immediately preceding the chosen witness.
                i = loop_witness
                for _ in range(n - loop_start - 1):
                    i = n - 1 if i == loop_start else i - 1
                    successor = lasso.next_index(i)
                    values[i] = right[i] or (left[i] and values[successor])
            # prefix is acyclic; ordinary backward propagation is enough.
            for i in range(loop_start - 1, -1, -1):
                values[i] = right[i] or (left[i] and values[i + 1])
            result = tuple(values)
        else:
            raise TypeError(f"unsupported formula node: {type(node).__name__}")

        truth[node] = result
        return result

    root_values = visit(formula)
    return EvaluationResult(satisfied=root_values[0], values=truth)
