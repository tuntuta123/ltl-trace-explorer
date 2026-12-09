# LTL Trace Generator & Visualizer

An interactive Python tool that, for an LTL formula, generates bounded
ultimately periodic traces (lassos `u · v^ω`) that satisfy or violate it,
evaluates them with a linear-time algorithm, and visualizes the prefix, the
period, and the truth value of every subformula at every position.

## Setup and running

```bash
python -m venv .venv
.venv\Scripts\Activate.ps1        # Windows PowerShell
# source .venv/bin/activate       # macOS / Linux
pip install -r requirements.txt

streamlit run app.py              # the application
python -m pytest -q               # all tests
python demo.py                    # evaluator on the command line
python -m ltl.benchmark           # timing experiments for the presentation
```

## Using the application

1. Enter a formula (or pick an example) in the sidebar, e.g. `G(p -> F q)`.
2. Choose the maximum prefix and period lengths and how many traces you want.
3. Press **Generate traces**. Satisfying and violating lassos are shown side
   by side with a status message:
   * **found** – the requested number of traces was found;
   * **exhausted** – every lasso within the bounds was checked (if none was
     found, none exists *within these bounds*);
   * **stopped** – the candidate budget or time limit was hit first, so
     nothing is concluded about unchecked traces.
4. Select a trace to see its graph (positions coloured by any chosen
   subformula), the subformula truth table, and the unrolled infinite word.
5. **Check your own trace** evaluates a lasso you type, e.g. prefix `p`,
   period `{} ; q`. **Performance** runs the timing experiments.

## Supported syntax

| Operator | Meaning | Example |
|---|---|---|
| `p`, `req_1` | atomic proposition (starts with a lowercase letter or `_`) | `grant` |
| `true`, `false` | constants | |
| `!` | not | `!p` |
| `&`, `\|`, `->` | and, or, implies | `p -> q` |
| `X`, `F`, `G` | next, eventually, globally | `G F p` |
| `U` | until | `p U q` |

Precedence from strongest to weakest: unary (`! X F G`), `U`, `&`, `|`, `->`.
`->` and `U` are right-associative. `GFp` is read as `G F p`.

## Project structure

```
ltl/ast.py          formula syntax tree, pretty-printer, subformula listing
ltl/grammar.lark    grammar;  ltl/parser.py  text -> AST with error positions
ltl/lasso.py        Lasso(prefix, loop) and its successor function
ltl/evaluator.py    O((|u|+|v|)·|φ|) evaluation of all subformulas
ltl/generator.py    bounded lasso enumeration and search (find_traces, explore)
ltl/benchmark.py    timing experiments
visualization/      Graphviz DOT, truth tables, lasso text parsing
app.py              Streamlit interface
tests/              unit, randomized (oracle), generator, visualization, integration
docs/algorithm.md   algorithms, correctness arguments, complexity
```

## Public API

```python
from ltl import Lasso, parse_formula, evaluate, explore, find_traces

formula = parse_formula("G(p -> F q)")
trace = Lasso(prefix=(frozenset({"p"}),), loop=(frozenset(), frozenset({"q"})))
evaluate(formula, trace).satisfied                 # True
result = explore(formula, max_prefix=2, max_period=3, max_results=3)
result.violating.traces[0].lasso, result.violating.status, result.violating.explanation()
```

## Limitations

* Bounded search is exponential in the bounds and the number of propositions
  (`Σ 2^(k(a+b))` encodings); it is protected by a candidate budget and time
  limit. "No trace within the bounds" is **not** a proof of
  unsatisfiability/validity – longer lassos may exist.
* Only future-time operators `X F G U` (plus Boolean ones); no `R`, `W`,
  `<->`, past-time operators, or full LTL-to-Büchi model checking.
* Proposition names must start with a lowercase letter (uppercase letters are
  reserved for operators so that `GFp` parses as `G F p`).

See [docs/algorithm.md](docs/algorithm.md) for how evaluation and generation work.
