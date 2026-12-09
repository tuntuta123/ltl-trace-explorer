"""DOT output, truth tables, and lasso text parsing."""

import pytest

from ltl import Lasso, evaluate, parse_formula
from visualization import lasso_dot, parse_lasso, parse_positions, truth_table, unrolled_positions

P, Q, E = frozenset({"p"}), frozenset({"q"}), frozenset()


def test_dot_has_nodes_chain_and_back_edge():
    lasso = Lasso((P,), (E, Q))
    dot = lasso_dot(lasso)
    for i in range(3):
        assert f"t{i} [" in dot
    assert "t0 -> t1;" in dot and "t1 -> t2;" in dot
    assert 't2:s -> t1:s [style=bold' in dot
    assert "cluster_loop" in dot


def test_dot_colours_by_truth_value():
    formula = parse_formula("p")
    lasso = Lasso((P,), (E,))
    dot = lasso_dot(lasso, evaluate(formula, lasso), formula, selected=1)
    t0 = next(line for line in dot.splitlines() if line.strip().startswith("t0 ["))
    t1 = next(line for line in dot.splitlines() if line.strip().startswith("t1 ["))
    assert "#d4edda" in t0 and "#f8d7da" in t1 and "penwidth=3" in t1


def test_single_position_self_loop():
    assert "t0:s -> t0:s [style=bold" in lasso_dot(Lasso((), (P,)))


def test_truth_table_rows_root_first():
    formula = parse_formula("G(p -> F q)")
    lasso = Lasso((P,), (E, Q))
    table = truth_table(formula, evaluate(formula, lasso), lasso)
    assert table.row_labels == ["G(p -> F q)", "p -> F q", "F q", "q", "p"]
    assert table.columns == ["t0", "t1 (loop)", "t2"]
    assert table.cells[0] == [True, True, True]
    assert table.cells[-1] == [True, False, False]


def test_unrolled_positions_wrap_to_loop_start():
    assert unrolled_positions(Lasso((P,), (E, Q)), 6) == [0, 1, 2, 1, 2, 1]


@pytest.mark.parametrize("text,expected", [
    ("", ()),
    ("p", (P,)),
    ("{p}; {}", (P, E)),
    ("p, q ; - ; q", (frozenset({"p", "q"}), E, Q)),
    ("p q", (frozenset({"p", "q"}),)),
])
def test_parse_positions(text, expected):
    assert parse_positions(text) == expected


def test_parse_lasso_requires_loop_and_valid_names():
    assert parse_lasso("p", "{} ; q") == Lasso((P,), (E, Q))
    with pytest.raises(ValueError):
        parse_lasso("p", "")
    with pytest.raises(ValueError):
        parse_lasso("1p", "q")
