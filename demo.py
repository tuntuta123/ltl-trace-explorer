"""Small command-line demonstration of the LTL core."""

import sys

from ltl import Lasso, evaluate, parse_formula

# Lassos print with "ω"; Windows consoles and pipes may default to a legacy
# code page (e.g. cp1252) that cannot encode it.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

formula = parse_formula("G(p -> F q)")
lasso = Lasso(
    prefix=(frozenset({"p"}),),
    loop=(frozenset(), frozenset({"q"})),
)
result = evaluate(formula, lasso)

print("Formula:", formula)
print("Lasso:", lasso)
print("Satisfies the formula:", result.satisfied)
print("\nSubformula truth values (one per represented position):")
for subformula, values in result.values.items():
    print(f"  {str(subformula):30} {values}")
