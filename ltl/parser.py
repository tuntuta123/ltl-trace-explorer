"""Lark-based parser for the project's supported LTL syntax."""

from __future__ import annotations

from importlib.resources import files

from lark import Lark, Transformer, UnexpectedInput, v_args

from .ast import (
    And, Atom, BoolConst, Eventually, Formula, Globally, Implies,
    Next, Not, Or, Until,
)


@v_args(inline=True)
class _ToAst(Transformer):
    def atom(self, name):
        return Atom(str(name))

    def bool_true(self, _token):
        return BoolConst(True)

    def bool_false(self, _token):
        return BoolConst(False)

    def grouped(self, child):
        return child

    def neg(self, child):
        return Not(child)

    def nxt(self, child):
        return Next(child)

    def ev(self, child):
        return Eventually(child)

    def glob(self, child):
        return Globally(child)

    def implication_expr(self, left, right=None):
        return left if right is None else Implies(left, right)

    def until_expr(self, left, right=None):
        return left if right is None else Until(left, right)

    def or_expr(self, first, *rest):
        result = first
        for right in rest:
            result = Or(result, right)
        return result

    def and_expr(self, first, *rest):
        result = first
        for right in rest:
            result = And(result, right)
        return result


_PARSER = Lark(files("ltl").joinpath("grammar.lark").read_text(), parser="lalr", start="start")
_TRANSFORMER = _ToAst()


def parse_formula(source: str) -> Formula:
    """Parse LTL text, raising ValueError on invalid input."""
    if not source.strip():
        raise ValueError("invalid LTL formula: the formula is empty")
    try:
        return _TRANSFORMER.transform(_PARSER.parse(source))
    except UnexpectedInput as exc:
        column = getattr(exc, "column", -1)
        token = getattr(exc, "token", None)
        at_end = getattr(token, "type", None) == "$END"
        if at_end or not isinstance(column, int) or column < 1:
            where = "unexpected end of formula"
        else:
            where = f"unexpected input at column {column}"
        if at_end or column < 1:
            context = f"{source.rstrip()}\n{' ' * len(source.rstrip())}^"
        else:
            context = exc.get_context(source).rstrip()
        raise ValueError(f"invalid LTL formula ({where}):\n{context}") from exc
