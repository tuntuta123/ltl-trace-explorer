"""Graphviz rendering of lassos and tabular views of evaluation results.

Everything here returns plain strings / lists so it can be tested without
Streamlit; ``app.py`` only displays the results.
"""

from __future__ import annotations

from dataclasses import dataclass

from ltl import EvaluationResult, Formula, Lasso
from ltl.ast import subformulas

TRUE_COLOR = "#d4edda"
TRUE_BORDER = "#2e7d32"
FALSE_COLOR = "#f8d7da"
FALSE_BORDER = "#c62828"
NEUTRAL_COLOR = "#eef2f7"


def valuation_label(valuation: frozenset[str]) -> str:
    return "{" + ", ".join(sorted(valuation)) + "}"


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"')


def lasso_dot(
    lasso: Lasso,
    evaluation: EvaluationResult | None = None,
    formula: Formula | None = None,
    selected: int | None = None,
) -> str:
    """DOT source for the lasso as a finite graph.

    Prefix positions form a chain; the loop is drawn in a box with a back edge
    from the last position to the loop start. If ``formula`` and
    ``evaluation`` are given, each position is coloured by the truth of that
    formula there (green = true, red = false). ``selected`` gets a thick border.
    """
    values = None
    if evaluation is not None and formula is not None:
        values = evaluation.values[formula]

    def node(i: int) -> str:
        label = f"t{i}\\n{_escape(valuation_label(lasso.states[i]))}"
        attrs = [f'label="{label}"']
        if values is None:
            attrs.append(f'fillcolor="{NEUTRAL_COLOR}"')
        else:
            fill, border = (TRUE_COLOR, TRUE_BORDER) if values[i] else (FALSE_COLOR, FALSE_BORDER)
            attrs += [f'fillcolor="{fill}"', f'color="{border}"']
        if i == selected:
            attrs.append("penwidth=3")
        return f"  t{i} [{', '.join(attrs)}];"

    lines = [
        "digraph lasso {",
        "  rankdir=LR;",
        '  bgcolor="transparent";',
        '  node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=12];',
        '  edge [fontname="Helvetica", fontsize=10, color="#8a94a6", fontcolor="#8a94a6"];',
        '  start [shape=point, width=0.12, label="", color="#8a94a6"];',
        "  start -> t0;",
    ]
    for i in range(lasso.loop_start):
        lines.append(node(i))
    lines.append("  subgraph cluster_loop {")
    lines.append('    label="period (repeats forever)"; style="dashed,rounded"; color="#8a94a6"; fontcolor="#8a94a6"; fontname="Helvetica"; fontsize=10;')
    for i in range(lasso.loop_start, lasso.length):
        lines.append("  " + node(i))
    lines.append("  }")
    for i in range(lasso.length - 1):
        lines.append(f"  t{i} -> t{i + 1};")
    last, back = lasso.length - 1, lasso.loop_start
    lines.append(f'  t{last}:s -> t{back}:s [style=bold, color="#42a5f5", fontcolor="#42a5f5", label="repeat"];')
    lines.append("}")
    return "\n".join(lines)


def unrolled_positions(lasso: Lasso, steps: int) -> list[int]:
    """Lasso position visited at each of the first ``steps`` time points."""
    positions, i = [], 0
    for _ in range(steps):
        positions.append(i)
        i = lasso.next_index(i)
    return positions


@dataclass(frozen=True)
class TruthTable:
    columns: list[str]  # "t0", "t1", ...
    row_labels: list[str]  # pretty-printed subformulas, root first
    cells: list[list[bool]]


def truth_table(
    formula: Formula, evaluation: EvaluationResult, lasso: Lasso | None = None
) -> TruthTable:
    """One row per distinct subformula (root first), one column per position."""
    nodes = list(reversed(subformulas(formula)))
    width = len(evaluation.values[formula])
    columns = [f"t{i}" for i in range(width)]
    if lasso is not None:
        columns = [
            f"t{i}" + (" (loop)" if i == lasso.loop_start else "")
            for i in range(width)
        ]
    return TruthTable(
        columns=columns,
        row_labels=[str(node) for node in nodes],
        cells=[list(evaluation.values[node]) for node in nodes],
    )


def parse_positions(text: str) -> tuple[frozenset[str], ...]:
    """Parse ``"p ; p,q ; {}"`` into valuations.

    Positions are separated by ``;``. Inside a position, propositions are
    separated by commas or spaces; braces are optional; ``{}``, ``-`` or an
    empty entry mean "no proposition holds".
    """
    text = text.strip()
    if not text:
        return ()
    result = []
    for chunk in text.split(";"):
        chunk = chunk.strip().strip("{}").strip()
        if chunk in ("", "-", "∅"):
            result.append(frozenset())
            continue
        names = [n for n in chunk.replace(",", " ").split() if n]
        for name in names:
            if not (name[0].isalpha() or name[0] == "_") or not all(c.isalnum() or c == "_" for c in name):
                raise ValueError(f"invalid proposition name: {name!r}")
        result.append(frozenset(names))
    return tuple(result)


def parse_lasso(prefix_text: str, loop_text: str) -> Lasso:
    loop = parse_positions(loop_text)
    if not loop:
        raise ValueError("the period (loop) needs at least one position")
    return Lasso(parse_positions(prefix_text), loop)
