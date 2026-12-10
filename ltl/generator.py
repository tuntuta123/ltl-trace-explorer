"""Bounded search for lassos that satisfy or violate an LTL formula.

The search enumerates every lasso ``prefix · loop^ω`` whose prefix has at most
``max_prefix`` positions and whose loop has between 1 and ``max_period``
positions, over the atomic propositions of the formula. Candidates are
produced lazily (one at a time, never stored) and classified with the
linear-time evaluator.

Many encodings describe the same infinite word, e.g. ``{p} · ({p})^ω`` and
``({p}, {p})^ω`` are both ``p p p ...``. Only the *canonical* (shortest)
encoding of each word is evaluated; it is always inside the same bounds, so
skipping the others loses nothing and never shows the user duplicates.

Complexity: with k propositions there are ``sum_{a<=P} sum_{1<=b<=Q}
2^(k(a+b))`` encodings, i.e. exponential in the bounds, while evaluating one
of them is O((a+b)·|φ|). The search therefore has a candidate budget and a
time limit, and reports honestly whether it finished.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from enum import Enum
from itertools import combinations, product
from typing import Iterable, Iterator

from .ast import Formula, atomic_propositions
from .evaluator import EvaluationResult, evaluate
from .lasso import Lasso

DEFAULT_MAX_CANDIDATES = 200_000
DEFAULT_TIMEOUT_SECONDS = 10.0


class SearchStatus(Enum):
    """Why a search for one truth value ended."""

    FOUND = "found"  # the requested number of traces was found
    EXHAUSTED = "exhausted"  # every lasso within the bounds was checked
    STOPPED = "stopped"  # candidate budget or time limit reached first


@dataclass(frozen=True)
class TraceMatch:
    lasso: Lasso
    evaluation: EvaluationResult


@dataclass(frozen=True)
class SearchResult:
    """Outcome of looking for lassos on which the formula has ``desired_truth``."""

    desired_truth: bool
    traces: tuple[TraceMatch, ...]
    status: SearchStatus
    candidates_checked: int  # distinct infinite words evaluated
    encodings_generated: int  # including skipped duplicate encodings
    search_space: int  # all encodings within the bounds
    elapsed_seconds: float
    max_prefix: int
    max_period: int
    stop_reason: str | None = None

    @property
    def completed(self) -> bool:
        """True when the bounded search space was fully explored."""
        return self.status is SearchStatus.EXHAUSTED

    def explanation(self) -> str:
        """Human-readable summary, careful not to over-claim."""
        kind = "satisfying" if self.desired_truth else "violating"
        bounds = f"prefix ≤ {self.max_prefix} and period ≤ {self.max_period}"
        found = len(self.traces)
        if self.status is SearchStatus.FOUND:
            return (f"Found {found} {kind} lasso(s) after checking "
                    f"{self.candidates_checked:,} distinct traces.")
        if self.status is SearchStatus.EXHAUSTED:
            if found:
                return (f"Only {found} {kind} lasso(s) exist with {bounds}; "
                        f"all {self.candidates_checked:,} distinct traces were checked.")
            return (f"No {kind} lasso exists with {bounds}: all "
                    f"{self.candidates_checked:,} distinct traces were checked. "
                    "Longer prefixes or periods might still contain one, so this "
                    "is not a proof that the formula is "
                    f"{'unsatisfiable' if self.desired_truth else 'valid'}.")
        return (f"Search stopped early ({self.stop_reason}) after checking "
                f"{self.candidates_checked:,} distinct traces; found {found} {kind} "
                "lasso(s). Nothing can be concluded about the unchecked traces.")


@dataclass(frozen=True)
class ExplorationResult:
    satisfying: SearchResult
    violating: SearchResult


# ---------------------------------------------------------------- enumeration

def valuations(propositions: Iterable[str]) -> tuple[frozenset[str], ...]:
    """All 2^k subsets of the propositions, smallest first, deterministic order."""
    props = sorted(set(propositions))
    return tuple(
        frozenset(subset)
        for size in range(len(props) + 1)
        for subset in combinations(props, size)
    )


def search_space_size(num_propositions: int, max_prefix: int, max_period: int) -> int:
    """Number of encodings: sum over a<=P, 1<=b<=Q of 2^(k(a+b))."""
    letters = 2 ** num_propositions
    return sum(
        letters ** (a + b)
        for a in range(max_prefix + 1)
        for b in range(1, max_period + 1)
    )


def enumerate_lassos(
    propositions: Iterable[str], max_prefix: int, max_period: int
) -> Iterator[Lasso]:
    """Yield every lasso encoding within the bounds, shortest total length first."""
    _check_bounds(max_prefix, max_period)
    letters = valuations(propositions)
    for total in range(1, max_prefix + max_period + 1):
        for a in range(min(max_prefix, total - 1), -1, -1):
            b = total - a
            if b > max_period:
                continue
            for prefix in product(letters, repeat=a):
                for loop in product(letters, repeat=b):
                    yield Lasso(prefix, loop)


def canonical(lasso: Lasso) -> Lasso:
    """Shortest encoding of the same infinite word.

    1. Replace the loop by its primitive root (``(x y x y)`` -> ``(x y)``).
    2. Roll the loop backwards into the prefix while the last prefix letter
       equals the last loop letter (``a · (b a)`` -> ``(a b)``).
    """
    loop = lasso.loop
    n = len(loop)
    for d in range(1, n + 1):
        if n % d == 0 and loop[:d] * (n // d) == loop:
            loop = loop[:d]
            break
    prefix = lasso.prefix
    while prefix and prefix[-1] == loop[-1]:
        prefix = prefix[:-1]
        loop = (loop[-1],) + loop[:-1]
    return Lasso(prefix, loop)


def is_canonical(lasso: Lasso) -> bool:
    return canonical(lasso) == lasso


# --------------------------------------------------------------------- search

def find_traces(
    formula: Formula,
    max_prefix: int,
    max_period: int,
    desired_truth: bool,
    max_results: int = 3,
    *,
    max_candidates: int = DEFAULT_MAX_CANDIDATES,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
) -> SearchResult:
    """Find up to ``max_results`` lassos on which ``formula`` evaluates to ``desired_truth``."""
    results = _search(formula, max_prefix, max_period, (desired_truth,),
                      max_results, max_candidates, timeout_seconds)
    return results[desired_truth]


def explore(
    formula: Formula,
    max_prefix: int,
    max_period: int,
    max_results: int = 3,
    *,
    max_candidates: int = DEFAULT_MAX_CANDIDATES,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
) -> ExplorationResult:
    """Search satisfying and violating lassos in a single pass."""
    results = _search(formula, max_prefix, max_period, (True, False),
                      max_results, max_candidates, timeout_seconds)
    return ExplorationResult(satisfying=results[True], violating=results[False])


def _check_bounds(max_prefix: int, max_period: int) -> None:
    if max_prefix < 0:
        raise ValueError("max_prefix must be at least 0")
    if max_period < 1:
        raise ValueError("max_period must be at least 1 (the loop cannot be empty)")


def _search(
    formula: Formula,
    max_prefix: int,
    max_period: int,
    wanted: tuple[bool, ...],
    max_results: int,
    max_candidates: int,
    timeout_seconds: float,
) -> dict[bool, SearchResult]:
    _check_bounds(max_prefix, max_period)
    if max_results < 1:
        raise ValueError("max_results must be at least 1")

    props = atomic_propositions(formula)
    space = search_space_size(len(props), max_prefix, max_period)
    found: dict[bool, list[TraceMatch]] = {truth: [] for truth in wanted}
    checked = generated = 0
    stop_reason: str | None = None
    start = time.perf_counter()
    deadline = start + timeout_seconds

    for lasso in enumerate_lassos(props, max_prefix, max_period):
        if all(len(found[t]) >= max_results for t in wanted):
            break
        if checked >= max_candidates:
            stop_reason = f"candidate budget of {max_candidates:,} reached"
            break
        # checking the clock is cheap relative to an evaluation, but not free
        if generated % 256 == 0 and time.perf_counter() > deadline:
            stop_reason = f"time limit of {timeout_seconds:g}s reached"
            break
        generated += 1
        if not is_canonical(lasso):
            continue
        checked += 1
        evaluation = evaluate(formula, lasso)
        bucket = found.get(evaluation.satisfied)
        if bucket is not None and len(bucket) < max_results:
            bucket.append(TraceMatch(lasso, evaluation))

    exhausted = stop_reason is None and generated == space
    elapsed = time.perf_counter() - start
    results = {}
    for truth in wanted:
        if len(found[truth]) >= max_results:
            status = SearchStatus.FOUND
        elif exhausted:
            status = SearchStatus.EXHAUSTED
        else:
            status = SearchStatus.STOPPED
        results[truth] = SearchResult(
            desired_truth=truth,
            traces=tuple(found[truth]),
            status=status,
            candidates_checked=checked,
            encodings_generated=generated,
            search_space=space,
            elapsed_seconds=elapsed,
            max_prefix=max_prefix,
            max_period=max_period,
            stop_reason=stop_reason if status is SearchStatus.STOPPED else None,
        )
    return results
