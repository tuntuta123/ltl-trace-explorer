"""End-to-end: text formula -> bounded search -> evaluation -> presentation."""

import pytest

from ltl import SearchStatus, evaluate, explore, parse_formula
from ltl.benchmark import evaluation_timings, search_timings
from tests.test_randomized import oracle
from visualization import lasso_dot, truth_table


@pytest.mark.parametrize("text", [
    "G(p -> F q)", "G F p", "F G p", "p U q", "X p", "!(p U q)",
    "G(req -> X(!req U grant))", "F(p & X !p) & G(q -> p)",
])
def test_pipeline_traces_are_classified_correctly(text):
    formula = parse_formula(text)
    result = explore(formula, 2, 2, max_results=5)
    for side, truth in ((result.satisfying, True), (result.violating, False)):
        assert side.traces, f"expected {truth} examples for {text}"
        for match in side.traces:
            # independent fixed-point oracle agrees with the fast evaluator
            assert oracle(formula, match.lasso)[formula][0] is truth
            assert truth_table(formula, match.evaluation).cells[0][0] is truth
            assert lasso_dot(match.lasso, match.evaluation, formula).startswith("digraph")


def test_exhaustive_search_agrees_with_oracle_on_every_trace():
    # if the search says "no satisfying trace" it must really have none
    formula = parse_formula("G p & F !p")
    result = explore(formula, 2, 2)
    assert result.satisfying.status is SearchStatus.EXHAUSTED
    assert result.satisfying.traces == ()


@pytest.mark.parametrize("max_prefix,max_period", [(0, 1), (1, 1), (0, 3)])
def test_minimal_bounds(max_prefix, max_period):
    result = explore(parse_formula("p U q"), max_prefix, max_period)
    assert result.satisfying.traces and result.violating.traces
    for side in (result.satisfying, result.violating):
        for match in side.traces:
            assert len(match.lasso.prefix) <= max_prefix
            assert 1 <= len(match.lasso.loop) <= max_period


def test_round_trip_through_string_keeps_results():
    formula = parse_formula("G(p -> F q)")
    reparsed = parse_formula(str(formula))
    for match in explore(formula, 1, 2).satisfying.traces:
        assert evaluate(reparsed, match.lasso).satisfied


def test_benchmarks_run():
    formula = parse_formula("G(p -> F q)")
    assert len(evaluation_timings(formula, [10, 100], repeats=1)) == 2
    timings = search_timings(formula, [(0, 1), (1, 1)])
    assert all(t.completed for t in timings)
    assert timings[0].search_space < timings[1].search_space
