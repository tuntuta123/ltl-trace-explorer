"""Small command-line demonstration of the LTL core."""

from ltl import Lasso, evaluate, parse_formula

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
    print(f"  {str(subformula):55} {values}")
