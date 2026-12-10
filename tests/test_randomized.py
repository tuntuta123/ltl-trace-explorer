"""Cross-check optimized evaluation against an independent fixed-point oracle."""

import random

from ltl import Lasso, evaluate
from ltl.ast import (
    And, Atom, BoolConst, Eventually, Globally, Implies,
    Next, Not, Or, Until,
)


def oracle(formula, lasso):
    """Intentionally slow monotone fixed-point implementation for testing."""
    n = lasso.length
    states = lasso.states
    memo = {}

    def solve(node):
        if node in memo:
            return memo[node]
        if isinstance(node, BoolConst):
            values = (node.value,) * n
        elif isinstance(node, Atom):
            values = tuple(node.name in states[i] for i in range(n))
        elif isinstance(node, Not):
            values = tuple(not x for x in solve(node.child))
        elif isinstance(node, And):
            values = tuple(a and b for a, b in zip(solve(node.left), solve(node.right)))
        elif isinstance(node, Or):
            values = tuple(a or b for a, b in zip(solve(node.left), solve(node.right)))
        elif isinstance(node, Implies):
            values = tuple((not a) or b for a, b in zip(solve(node.left), solve(node.right)))
        elif isinstance(node, Next):
            child = solve(node.child)
            values = tuple(child[lasso.next_index(i)] for i in range(n))
        else:
            if isinstance(node, (Eventually, Globally)):
                child = solve(node.child)
            else:
                left, right = solve(node.left), solve(node.right)
            # F and U use least fixed points; G uses the greatest fixed point.
            values = (True,) * n if isinstance(node, Globally) else (False,) * n
            while True:
                if isinstance(node, Eventually):
                    updated = tuple(child[i] or values[lasso.next_index(i)] for i in range(n))
                elif isinstance(node, Globally):
                    updated = tuple(child[i] and values[lasso.next_index(i)] for i in range(n))
                else:
                    updated = tuple(right[i] or (left[i] and values[lasso.next_index(i)]) for i in range(n))
                if values == updated:
                    break
                values = updated
        memo[node] = values
        return values

    solve(formula)
    return memo


def random_formula(rng, depth):
    if depth == 0:
        return rng.choice([Atom("p"), Atom("q"), BoolConst(True), BoolConst(False)])
    op = rng.randrange(8)
    if op in (0, 1, 2, 3):
        child = random_formula(rng, depth-1)
        return [Not, Next, Eventually, Globally][op](child)
    left = random_formula(rng, depth-1)
    right = random_formula(rng, depth-1)
    return [And, Or, Implies, Until][op-4](left, right)


def test_random_formulas_agree_with_fixed_point_oracle():
    rng = random.Random(2026)
    valuations = [frozenset(), frozenset({"p"}), frozenset({"q"}), frozenset({"p", "q"})]
    for _ in range(500):
        p = rng.randrange(4)
        l = rng.randrange(1, 5)
        trace = Lasso(
            tuple(rng.choice(valuations) for _ in range(p)),
            tuple(rng.choice(valuations) for _ in range(l)),
        )
        formula = random_formula(rng, rng.randrange(1, 5))
        expected = oracle(formula, trace)
        actual = evaluate(formula, trace)
        for subformula, values in expected.items():
            assert actual.values[subformula] == values
