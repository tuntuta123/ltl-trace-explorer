# LTL Trace Generator & Visualizer — Core (Version 0.1)

This is the verified core engine that evaluates LTL formulas over ultimately periodic infinite words (`prefix · loop^ω`). The trace generator and Streamlit visualizer are intentionally not included yet.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q
python demo.py
```

On Windows PowerShell, activate with `.venv\\Scripts\\Activate.ps1`.

## Supported syntax

- atomic propositions: `p`, `q`, `request`, `grant`
- Boolean: `true`, `false`, `!`, `&`, `|`, `->`
- temporal: `X`, `F`, `G`, `U`
- parentheses, e.g. `G(request -> F grant)`
- Precedence from highest to lowest: unary (`!`, `X`, `F`, `G`), `U`, `&`, `|`, `->`; implication and until associate to the right.

## Public API

```python
from ltl import Lasso, parse_formula, evaluate

formula = parse_formula("G(p -> F q)")
trace = Lasso(prefix=(frozenset({"p"}),),
              loop=(frozenset(), frozenset({"q"})))
result = evaluate(formula, trace)
assert result.satisfied is True
```

`result.values` maps each subformula node to a tuple of truth values, one for each represented position, starting at index zero. The *input infinite word* starts at index zero, even when the prefix is empty. The repeating loop must be nonempty.

## Evaluation algorithm

The evaluator computes truth values bottom-up. `F` and `G` use the fact that every position in a directed cycle can reach every other cycle position. `U` uses a witness of its right operand on the cycle, then propagates backward and processes the acyclic prefix. In the absence of a witness on the cycle, `U` is false everywhere on the cycle. This enforces the correct *least* fixed point. Time and space are O(N × M), where N is the number of represented positions and M is the AST size (assuming constant-time set membership and dict lookup).

## Next steps

1. Implement bounded candidate lasso generation and explicit search-completion status.
2. Implement a Streamlit interface and subformula truth table.
3. Add property-based, integration, and performance tests.
