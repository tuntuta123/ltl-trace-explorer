"""Bounded lasso generation and search-status reporting."""

import pytest

from ltl import Lasso, SearchStatus, evaluate, explore, find_traces, parse_formula
from ltl.generator import (
    canonical, enumerate_lassos, is_canonical, search_space_size, valuations,
)

E, P, Q, PQ = frozenset(), frozenset({"p"}), frozenset({"q"}), frozenset({"p", "q"})


def word(lasso, length=24):
    """First `length` letters of the infinite word (for semantic comparisons)."""
    return tuple(lasso.states[i] for i in _positions(lasso, length))


def _positions(lasso, length):
    i = 0
    for _ in range(length):
        yield i
        i = lasso.next_index(i)


def test_valuations_are_the_powerset():
    assert valuations(["q", "p"]) == (E, P, Q, PQ)
    assert valuations([]) == (E,)


@pytest.mark.parametrize("k,a,b", [(0, 0, 1), (1, 2, 3), (2, 1, 2), (3, 1, 2)])
def test_enumeration_matches_search_space_formula(k, a, b):
    props = ["p", "q", "r"][:k]
    lassos = list(enumerate_lassos(props, a, b))
    assert len(lassos) == search_space_size(k, a, b)
    assert len(set(lassos)) == len(lassos)
    assert all(len(l.prefix) <= a and 1 <= len(l.loop) <= b for l in lassos)


def test_search_space_numbers_from_the_plan():
    assert search_space_size(3, 1, 2) == 648
    assert search_space_size(3, 2, 3) == 42_632
    assert search_space_size(3, 3, 3) == 341_640


def test_enumeration_is_shortest_first():
    lengths = [l.length for l in enumerate_lassos(["p"], 2, 2)]
    assert lengths == sorted(lengths)


@pytest.mark.parametrize("lasso,expected", [
    (Lasso((P,), (P,)), Lasso((), (P,))),
    (Lasso((), (P, P)), Lasso((), (P,))),
    (Lasso((), (P, Q, P, Q)), Lasso((), (P, Q))),
    (Lasso((P,), (Q, P)), Lasso((), (P, Q))),
    (Lasso((E, P), (Q, P)), Lasso((E,), (P, Q))),
    (Lasso((Q,), (P,)), Lasso((Q,), (P,))),
])
def test_canonical_form(lasso, expected):
    assert canonical(lasso) == expected
    assert word(lasso) == word(expected)


def test_canonical_forms_are_unique_per_word():
    seen = {}
    for lasso in enumerate_lassos(["p"], 2, 3):
        if is_canonical(lasso):
            w = word(lasso, 40)
            assert w not in seen, (lasso, seen.get(w))
            seen[w] = lasso
    # every encoding maps to an already-enumerated canonical lasso
    for lasso in enumerate_lassos(["p"], 2, 3):
        assert canonical(lasso) in seen.values()


def test_finds_satisfying_and_violating_examples():
    formula = parse_formula("G(p -> F q)")
    result = explore(formula, 2, 3, max_results=3)
    for side, truth in ((result.satisfying, True), (result.violating, False)):
        assert side.status is SearchStatus.FOUND
        assert len(side.traces) == 3
        for match in side.traces:
            assert evaluate(formula, match.lasso).satisfied is truth
            assert match.evaluation.satisfied is truth


def test_results_are_distinct_words():
    result = find_traces(parse_formula("F p"), 2, 3, True, max_results=50)
    words = [word(m.lasso, 40) for m in result.traces]
    assert len(set(words)) == len(words)


def test_unsatisfiable_formula_reports_exhaustion():
    result = explore(parse_formula("p & !p"), 2, 2)
    assert result.satisfying.status is SearchStatus.EXHAUSTED
    assert result.satisfying.traces == ()
    assert result.satisfying.completed
    assert "No satisfying lasso" in result.satisfying.explanation()
    assert "not a proof" in result.satisfying.explanation()
    assert result.violating.status is SearchStatus.FOUND


def test_valid_formula_has_no_violating_trace():
    result = find_traces(parse_formula("G p | F !p"), 2, 2, False)
    assert result.status is SearchStatus.EXHAUSTED
    assert result.traces == ()


def test_constant_formula_without_propositions():
    result = explore(parse_formula("true"), 1, 1)
    assert len(result.satisfying.traces) == 1
    assert result.violating.status is SearchStatus.EXHAUSTED


def test_bounds_too_small_to_find_a_trace():
    # needs p false at time 0 and 1 then p forever: prefix of length 2
    formula = parse_formula("!p & X !p & X X G p")
    assert find_traces(formula, 1, 1, True).status is SearchStatus.EXHAUSTED
    assert find_traces(formula, 2, 1, True, max_results=1).status is SearchStatus.FOUND


def test_candidate_budget_stops_search():
    formula = parse_formula("p & !p")
    result = find_traces(formula, 3, 3, True, max_candidates=10)
    assert result.status is SearchStatus.STOPPED
    assert not result.completed
    assert result.candidates_checked == 10
    assert "budget" in result.explanation()


def test_time_limit_stops_search():
    result = find_traces(parse_formula("p & !p"), 3, 3, True, timeout_seconds=0)
    assert result.status is SearchStatus.STOPPED
    assert "time limit" in result.stop_reason


def test_fewer_results_than_requested_but_exhausted():
    # with one proposition and tiny bounds only ({p})^ω satisfies G p
    result = find_traces(parse_formula("G p"), 0, 1, True, max_results=3)
    assert result.status is SearchStatus.EXHAUSTED
    assert [m.lasso for m in result.traces] == [Lasso((), (P,))]
    assert "Only 1" in result.explanation()


@pytest.mark.parametrize("kwargs", [
    {"max_prefix": -1, "max_period": 1},
    {"max_prefix": 0, "max_period": 0},
])
def test_invalid_bounds(kwargs):
    with pytest.raises(ValueError):
        find_traces(parse_formula("p"), desired_truth=True, **kwargs)


def test_invalid_max_results():
    with pytest.raises(ValueError):
        find_traces(parse_formula("p"), 1, 1, True, max_results=0)
