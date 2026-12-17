"""LTL Trace Explorer — Streamlit interface.

Run with:  streamlit run app.py
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from ltl import SearchResult, SearchStatus, evaluate, explore, parse_formula
from ltl.ast import atomic_propositions
from ltl.benchmark import evaluation_timings, search_timings
from ltl.generator import DEFAULT_MAX_CANDIDATES, search_space_size
from visualization import lasso_dot, parse_lasso, truth_table, unrolled_positions, valuation_label

EXAMPLES = {
    "Response: G(p -> F q)": "G(p -> F q)",
    "Infinitely often: G F p": "G F p",
    "Eventually always: F G p": "F G p",
    "Until: p U q": "p U q",
    "Next: X p": "X p",
    "Request/grant: G(req -> X(!req U grant))": "G(req -> X(!req U grant))",
    "Unsatisfiable: p & !p": "p & !p",
    "Valid: p | !p": "p | !p",
}

st.set_page_config(page_title="LTL Trace Explorer", page_icon="∞", layout="wide")


# ------------------------------------------------------------------ helpers

def show_truth_table(formula, evaluation, lasso, selected=None) -> None:
    table = truth_table(formula, evaluation, lasso)
    frame = pd.DataFrame(
        [["✓" if v else "✗" for v in row] for row in table.cells],
        index=table.row_labels,
        columns=table.columns,
    )
    frame.index.name = "subformula"

    def colour(value):
        return ("background-color: #d4edda; color: #1b5e20" if value == "✓"
                else "background-color: #f8d7da; color: #b71c1c")

    styled = frame.style.map(colour)
    if selected is not None:
        col = table.columns[selected]
        styled = styled.set_properties(subset=[col], **{"font-weight": "bold", "border": "2px solid #1565c0"})
    st.dataframe(styled, width="stretch")
    st.caption("Rows are all distinct subformulas (whole formula first); "
               "columns are the represented positions. The value at t0 of the "
               "first row is the overall result.")


def show_unrolled(lasso, evaluation, formula, steps: int) -> None:
    positions = unrolled_positions(lasso, steps)
    values = evaluation.values[formula]
    frame = pd.DataFrame(
        {
            "time": [f"{k}" for k in range(steps)],
            "lasso position": [f"t{i}" for i in positions],
            "letter": [valuation_label(lasso.states[i]) for i in positions],
            "formula holds": ["✓" if values[i] else "✗" for i in positions],
        }
    ).set_index("time").T
    st.dataframe(frame, width="stretch")


def position_picker(formula, lasso, evaluation, key: str) -> int:
    """Clickable t0…tN buttons plus Previous/Next; returns the selected position.

    "Next" follows the infinite word, so from the last loop position it jumps
    back to the loop start (the blue "repeat" edge).
    """
    # one state entry per trace, so switching traces starts again at t0.
    # The prefix and the period get separate button groups (like the graph),
    # kept in sync with a single selected position.
    state_key = f"{key}-pos-{lasso}"
    prefix_key, loop_key = f"{state_key}-prefix", f"{state_key}-loop"
    prefix_positions = list(range(lasso.loop_start))
    loop_positions = list(range(lasso.loop_start, lasso.length))

    def select(i: int) -> None:
        st.session_state[state_key] = i
        st.session_state[prefix_key] = i if i < lasso.loop_start else None
        st.session_state[loop_key] = i if i >= lasso.loop_start else None

    if state_key not in st.session_state:
        select(0)

    def step(forward: bool) -> None:
        i = st.session_state[state_key]
        select(lasso.next_index(i) if forward else max(i - 1, 0))

    def clicked(widget_key: str) -> None:
        value = st.session_state[widget_key]
        # clicking the already selected button would deselect it; keep it instead
        select(st.session_state[state_key] if value is None else value)

    current = st.session_state[state_key]
    prev_col, next_col, _ = st.columns([1, 1, 3])
    prev_col.button("◀ Previous", key=f"{state_key}-prev", on_click=step, args=(False,),
                    disabled=current == 0, width="stretch")
    next_col.button("Next ▶", key=f"{state_key}-next", on_click=step, args=(True,),
                    width="stretch", help="Follows the trace: after the last period "
                    "position it jumps back to the start of the period.")

    def label(i: int) -> str:
        return f"t{i}"

    if prefix_positions:
        prefix_col, loop_col = st.columns([len(prefix_positions) + 1, len(loop_positions) + 2])
        with prefix_col:
            st.pills("Prefix (visited once)", prefix_positions, key=prefix_key,
                     format_func=label, on_change=clicked, args=(prefix_key,))
    else:
        loop_col = st.container()
    with loop_col:
        with st.container(border=True):
            st.pills("Period ↻ (repeats forever)", loop_positions, key=loop_key,
                     format_func=label, on_change=clicked, args=(loop_key,))
    selected = st.session_state[state_key]

    letter = valuation_label(lasso.states[selected])
    holds = evaluation.values[formula][selected]
    part = "period" if selected >= lasso.loop_start else "prefix"
    st.caption(f"t{selected} ({part}): letter {letter}; whole formula "
               f"{'holds ✓' if holds else 'fails ✗'} from here. "
               f"Next position: t{lasso.next_index(selected)}.")
    return selected


def show_lasso_details(formula, lasso, evaluation, key: str) -> None:
    st.markdown(f"**Trace:** `{lasso}`")
    st.caption(f"prefix length {len(lasso.prefix)}, period length {len(lasso.loop)}; "
               f"the period starts at t{lasso.loop_start}")

    selected = position_picker(formula, lasso, evaluation, key)
    # the graph is drawn above the subformula picker but depends on its value,
    # so reserve its place now and fill it once the picker has been read
    graph_slot = st.empty()

    st.markdown("**Subformula truth values**")
    rows = truth_table(formula, evaluation).row_labels
    colour_by = st.selectbox("Colour graph positions by subformula", rows, key=f"{key}-colour")
    node = next(n for n in evaluation.values if str(n) == colour_by)
    show_truth_table(formula, evaluation, lasso, selected)

    graph_slot.graphviz_chart(lasso_dot(lasso, evaluation, node, selected=selected))

    with st.expander("Unrolled infinite word"):
        steps = st.slider("Time steps", lasso.length, max(4 * lasso.length, 12),
                          max(2 * lasso.length + 2, 8), key=f"{key}-steps")
        show_unrolled(lasso, evaluation, formula, steps)


def show_search_result(formula, result: SearchResult, key: str) -> None:
    text = result.explanation()
    if result.status is SearchStatus.FOUND:
        st.success(text)
    elif result.status is SearchStatus.EXHAUSTED:
        (st.info if result.traces else st.warning)(text)
    else:
        st.error(text)
    if not result.traces:
        return
    labels = [f"#{i + 1}: {m.lasso}" for i, m in enumerate(result.traces)]
    # radio buttons for a few traces; a searchable dropdown once the list gets long
    picker = st.radio if len(labels) <= 10 else st.selectbox
    choice = picker(f"Trace ({len(labels)} found)", range(len(labels)),
                    format_func=lambda i: labels[i], key=f"{key}-choice")
    match = result.traces[choice]
    show_lasso_details(formula, match.lasso, match.evaluation, key)


# ------------------------------------------------------------------ sidebar

with st.sidebar:
    st.header("Formula")
    example = st.selectbox("Example", ["(custom)"] + list(EXAMPLES))
    default = EXAMPLES.get(example, "G(p -> F q)")
    formula_text = st.text_input("LTL formula", value=default, key=f"formula-{example}")
    st.caption("Syntax: `! & | -> X F G U true false`, parentheses. "
               "Propositions start with a lowercase letter or `_`. "
               "Precedence: unary > U > & > | > ->.")

    st.header("Search bounds")
    max_prefix = st.number_input("Maximum prefix length", 0, 8, 2)
    max_period = st.number_input("Maximum period length", 1, 8, 3)
    max_results = st.number_input(
        "Traces per category", min_value=1, value=3, step=1,
        help="No upper limit: the candidate budget and time limit under "
             "Safeguards stop the search if it gets too large.")
    with st.expander("Safeguards"):
        max_candidates = st.number_input("Candidate budget", 1, 5_000_000,
                                         DEFAULT_MAX_CANDIDATES, step=10_000)
        timeout = st.number_input("Time limit (seconds)", 0.5, 120.0, 10.0, step=0.5)

st.title("LTL Trace Explorer")
st.caption("Generate and inspect ultimately periodic traces  u·vω  for LTL formulas.")
st.caption("Developed by Mehmet Tuna Özkalkanlı and Roman Zalutskyi")

try:
    formula = parse_formula(formula_text)
except ValueError as error:
    st.error("Could not parse the formula.")
    st.code(str(error), language="text")
    st.stop()

props = sorted(atomic_propositions(formula))
space = search_space_size(len(props), int(max_prefix), int(max_period))
c1, c2, c3 = st.columns(3)
c1.metric("Parsed formula", str(formula))
c2.metric("Propositions", ", ".join(props) if props else "none")
c3.metric("Encodings within bounds", f"{space:,}")
if space > max_candidates:
    st.warning(f"The bounded search space ({space:,} encodings) exceeds the candidate "
               f"budget ({max_candidates:,}). The search may stop before it is complete.")

generate_tab, check_tab, perf_tab = st.tabs(["Generate traces", "Check your own trace", "Performance"])

with generate_tab:
    if st.button("Generate traces", type="primary"):
        with st.spinner("Searching bounded lassos…"):
            st.session_state["exploration"] = (
                str(formula),
                explore(formula, int(max_prefix), int(max_period), int(max_results),
                        max_candidates=int(max_candidates), timeout_seconds=float(timeout)),
            )
    stored = st.session_state.get("exploration")
    if stored is None or stored[0] != str(formula):
        st.info("Press **Generate traces** to search for satisfying and violating lassos.")
    else:
        result = stored[1]
        sat = result.satisfying
        st.caption(f"Checked {sat.candidates_checked:,} distinct traces "
                   f"({sat.encodings_generated:,} encodings, duplicates skipped) "
                   f"in {sat.elapsed_seconds * 1000:.1f} ms.")
        left, right = st.columns(2)
        with left:
            st.subheader("✓ Satisfying")
            show_search_result(formula, result.satisfying, "sat")
        with right:
            st.subheader("✗ Violating")
            show_search_result(formula, result.violating, "viol")

with check_tab:
    st.write("Type a lasso: positions separated by `;`, propositions by `,`; "
             "use `{}` for a position where nothing holds.")
    a, b = st.columns(2)
    prefix_text = a.text_input("Prefix u", "p")
    loop_text = b.text_input("Period v (repeats forever)", "{} ; q")
    try:
        lasso = parse_lasso(prefix_text, loop_text)
    except ValueError as error:
        st.error(str(error))
    else:
        evaluation = evaluate(formula, lasso)
        if evaluation.satisfied:
            st.success(f"`{lasso}` satisfies `{formula}`.")
        else:
            st.error(f"`{lasso}` violates `{formula}`.")
        show_lasso_details(formula, lasso, evaluation, "custom")

with perf_tab:
    st.write("Evaluating **one** lasso is linear in its length; **searching** all "
             "bounded lassos grows exponentially with the bounds.")
    if st.button("Run evaluation benchmark"):
        timings = evaluation_timings(formula, [100, 1_000, 5_000, 10_000, 50_000, 100_000])
        frame = pd.DataFrame({"lasso length": [t.length for t in timings],
                              "milliseconds": [t.seconds * 1000 for t in timings]})
        st.line_chart(frame, x="lasso length", y="milliseconds")
        st.dataframe(frame, hide_index=True)
    if st.button("Run search benchmark"):
        bounds = [(0, 1), (1, 1), (1, 2), (2, 2), (2, 3), (3, 3)]
        timings = search_timings(formula, bounds, int(max_candidates), float(timeout))
        st.dataframe(pd.DataFrame([{
            "max prefix": t.max_prefix, "max period": t.max_period,
            "encodings": t.search_space, "distinct traces checked": t.candidates_checked,
            "seconds": round(t.seconds, 4), "complete": t.completed,
        } for t in timings]), hide_index=True)
