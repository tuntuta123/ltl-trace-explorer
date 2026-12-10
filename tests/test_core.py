"""Focused semantics, parser, and lasso behavior tests."""

import pytest

from ltl import Lasso, evaluate, parse_formula
from ltl.ast import And, Atom, Eventually, Globally, Implies, Next, Not, Until


def mk(prefix=(), loop=((),)):
    return Lasso(
        prefix=tuple(frozenset(s) for s in prefix),
        loop=tuple(frozenset(s) for s in loop),
    )


def sat(formula, prefix=(), loop=((),)):
    return evaluate(parse_formula(formula), mk(prefix, loop)).satisfied


def test_lasso_successors():
    trace = mk(prefix=(("p",),), loop=((), ("q",)))
    assert [trace.next_index(i) for i in range(trace.length)] == [1, 2, 1]


def test_empty_loop_rejected():
    with pytest.raises(ValueError):
        mk(loop=())


def test_parser_precedence_and_associativity():
    assert parse_formula("G(p -> F q)") == Globally(
        Implies(Atom("p"), Eventually(Atom("q")))
    )
    assert parse_formula("!p & q") == And(Not(Atom("p")), Atom("q"))
    assert parse_formula("p U q U r") == Until(Atom("p"), Until(Atom("q"), Atom("r")))
    assert parse_formula("X p -> q") == Implies(Next(Atom("p")), Atom("q"))


def test_parser_rejects_bad_formula():
    with pytest.raises(ValueError):
        parse_formula("G(p -> )")


@pytest.mark.parametrize("formula,prefix,loop,expected", [
    ("F p", (), ((), ("p",)), True),
    ("F p", (), ((),), False),
    ("G p", (), (("p",),), True),
    ("G p", (), (("p",), ()), False),
    ("p U q", (), (("p",), ("q",)), True),
    ("p U q", (), (("p",),), False),
    ("X p", (), (("p",), ()), False),
    ("G F p", (), (("p",), ()), True),
    ("F G p", (), (("p",), ()), False),
    ("G F p", (("p",),), ((),), False),
    ("F G p", (("p",),), (("p",),), True),
    ("G(p -> F q)", (("p",),), ((), ("q",)), True),
    ("G(p -> F q)", (("p",),), ((),), False),
    ("p U q", (("p",),), (("q",),), True),
    ("p U q", (("p",),), (("p",),), False),
    ("true", (), ((),), True),
    ("false", (), ((),), False),
])
def test_semantics(formula, prefix, loop, expected):
    assert sat(formula, prefix, loop) is expected


def test_subformula_truth_at_all_positions():
    formula = parse_formula("G(p -> F q)")
    trace = mk(prefix=(("p",),), loop=((), ("q",)))
    result = evaluate(formula, trace)
    assert result.satisfied is True
    assert result.values[Atom("p")] == (True, False, False)
    assert result.values[Atom("q")] == (False, False, True)
    assert result.values[Eventually(Atom("q"))] == (True, True, True)
    assert result.values[formula] == (True, True, True)
