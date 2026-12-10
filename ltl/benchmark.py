"""Small timing experiments for the presentation.

* evaluation_timings: time to evaluate one formula on lassos of growing
  length (expected: linear in |u|+|v|).
* search_timings: time and candidates for bounded search with growing bounds
  (expected: exponential in the bounds).
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass

from .ast import Formula, atomic_propositions
from .evaluator import evaluate
from .generator import explore
from .lasso import Lasso


@dataclass(frozen=True)
class EvalTiming:
    length: int
    seconds: float


@dataclass(frozen=True)
class SearchTiming:
    max_prefix: int
    max_period: int
    search_space: int
    candidates_checked: int
    seconds: float
    completed: bool


def random_lasso(propositions, length: int, rng: random.Random) -> Lasso:
    props = sorted(propositions)
    states = [frozenset(p for p in props if rng.random() < 0.5) for _ in range(length)]
    split = rng.randrange(length)  # loop gets at least one position
    return Lasso(tuple(states[:split]), tuple(states[split:]))


def evaluation_timings(
    formula: Formula, lengths, repeats: int = 3, seed: int = 0
) -> list[EvalTiming]:
    rng = random.Random(seed)
    props = atomic_propositions(formula) or {"p"}
    timings = []
    for length in lengths:
        lasso = random_lasso(props, length, rng)
        best = float("inf")
        for _ in range(repeats):
            start = time.perf_counter()
            evaluate(formula, lasso)
            best = min(best, time.perf_counter() - start)
        timings.append(EvalTiming(length, best))
    return timings


def search_timings(
    formula: Formula, bounds, max_candidates: int = 200_000, timeout_seconds: float = 10.0
) -> list[SearchTiming]:
    """Time an exhaustive-as-possible search (ask for an impossible number of results)."""
    timings = []
    for max_prefix, max_period in bounds:
        result = explore(formula, max_prefix, max_period, max_results=10**9,
                         max_candidates=max_candidates, timeout_seconds=timeout_seconds)
        sat = result.satisfying
        timings.append(SearchTiming(max_prefix, max_period, sat.search_space,
                                    sat.candidates_checked, sat.elapsed_seconds,
                                    sat.completed))
    return timings


if __name__ == "__main__":
    from .parser import parse_formula

    phi = parse_formula("G(p -> F q) & (p U (q | r))")
    print(f"Evaluation time for {phi}")
    for t in evaluation_timings(phi, [10, 100, 1_000, 10_000, 100_000]):
        print(f"  length {t.length:>7,}: {t.seconds * 1000:9.3f} ms")
    print(f"\nExhaustive bounded search for {phi} (3 propositions)")
    for t in search_timings(phi, [(0, 1), (1, 1), (1, 2), (2, 2), (2, 3), (3, 3)]):
        status = "complete" if t.completed else "stopped"
        print(f"  prefix<={t.max_prefix} period<={t.max_period}: "
              f"{t.search_space:>9,} encodings, {t.candidates_checked:>8,} distinct, "
              f"{t.seconds:7.3f} s ({status})")
