"""Pretty-printing, subformula listing, and parser error handling."""

import random

import pytest

from ltl import Lasso, parse_formula
from ltl.ast import Atom, BoolConst, Eventually, Globally, Implies, subformulas
from tests.test_randomized import random_formula


@pytest.mark.parametrize("text", [
    "G(p -> F q)",
    "p U q U r",
    "(p U q) U r",
    "(p -> q) -> r",
    "p -> q -> r",
    "!(p & q)",
    "!p & q",
    "p & q | r",
    "p & (q | r)",
    "(p | q) & r",
    "X X p",
    "G F p & F G !q",
    "F(p U q)",
    "true | false",
])
def test_pretty_print_round_trip(text):
    formula = parse_formula(text)
    assert parse_formula(str(formula)) == formula


def test_pretty_print_is_readable():
    assert str(parse_formula("G(p->F q)")) == "G(p -> F q)"
    assert str(parse_formula("((p))")) == "p"
    assert str(parse_formula("!(p & q)")) == "!(p & q)"


def test_random_round_trip():
    rng = random.Random(7)
    for _ in range(500):
        formula = random_formula(rng, rng.randrange(1, 6))
        assert parse_formula(str(formula)) == formula


def test_subformulas_children_first_without_duplicates():
    formula = parse_formula("G(p -> F p)")
    assert subformulas(formula) == (
        Atom("p"), Eventually(Atom("p")),
        Implies(Atom("p"), Eventually(Atom("p"))), formula,
    )
    assert subformulas(BoolConst(True)) == (BoolConst(True),)


@pytest.mark.parametrize("name", ["true_x", "falsehood", "trueish", "pA1", "_tmp"])
def test_identifiers_that_start_like_keywords_are_atoms(name):
    assert parse_formula(name) == Atom(name)


def test_keywords_still_parse():
    assert parse_formula("true") == BoolConst(True)
    assert parse_formula("GF p") == Globally(Eventually(Atom("p")))


@pytest.mark.parametrize("bad,fragment", [
    ("", "empty"),
    ("   ", "empty"),
    ("G(p -> )", "column"),
    ("p &", "end of formula"),
    ("p q", "column"),
])
def test_parse_errors_explain_location(bad, fragment):
    with pytest.raises(ValueError, match=fragment):
        parse_formula(bad)


def test_lasso_str():
    lasso = Lasso((frozenset({"p"}),), (frozenset(), frozenset({"q", "p"})))
    assert str(lasso) == "{p} · ({}, {p, q})^ω"
    assert str(Lasso((), (frozenset(),))) == "({})^ω"
    two = Lasso((frozenset({"q"}), frozenset()), (frozenset({"q"}),))
    assert str(two) == "{q}, {} · ({q})^ω"
