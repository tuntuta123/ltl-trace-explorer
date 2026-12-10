# Algorithms

## 1. Lassos

An ultimately periodic word `σ = u · v^ω` (prefix `u`, non-empty period `v`)
is stored as the finite sequence `u v` of `N = |u| + |v|` positions with the
successor function

```
next(i) = i + 1     if i < N - 1
next(i) = |u|       if i = N - 1      (jump back to the loop start)
```

Every position of the infinite word corresponds to one of these `N`
positions, and two infinite-word positions mapping to the same `i` have the
same future. So the truth of every formula is determined by its values at the
`N` represented positions: `σ ⊨ φ` iff `φ` holds at position 0.

## 2. Evaluation in O(N · |φ|)

The evaluator computes, bottom-up over the syntax tree, a Boolean array
`T[ψ][0..N-1]` for each distinct subformula `ψ`.

* **Atoms, constants, `! & | ->`** – pointwise, O(N).
* **`X ψ`** – `T[Xψ][i] = T[ψ][next(i)]`, O(N).
* **`F ψ`** – inside the loop every position reaches every other loop
  position, so `F ψ` has the same value at all loop positions: true iff `ψ`
  holds somewhere on the loop. Then for the prefix, backwards:
  `T[Fψ][i] = T[ψ][i] ∨ T[Fψ][i+1]`.
* **`G ψ`** – dually: on the loop, true iff `ψ` holds at every loop position;
  prefix backwards with `∧`.
* **`ψ U χ`** – recurrence `T[i] = T[χ][i] ∨ (T[ψ][i] ∧ T[next(i)])`.
  `U` is the *least* fixed point of this recurrence, which matters on the
  cycle: if `χ` never holds on the loop, `ψ U χ` is false at every loop
  position (even if `ψ` holds everywhere – a naive cyclic evaluation would
  wrongly say true). Otherwise pick a loop position `w` with `χ` true, set
  `T[w] = true`, and walk backwards around the cycle once (`w-1, w-2, …`,
  wrapping from the loop start to `N-1`); each step only needs the already
  computed successor. Then process the prefix backwards.

Each subformula takes O(N), there are at most `|φ|` distinct subformulas
(shared ones are memoised), so time and space are **O(N · |φ|)**.

**Testing.** Besides hand-written cases (including the two classic traps:
`p U q` with `p` forever and `q` never, and `G F p` with `p` only in the
prefix), the evaluator is compared on 500 random formulas and lassos with a
deliberately slow, independent oracle that iterates the fixed-point equations
of `F`, `G`, `U` until stable (least fixed point for `F`/`U`, greatest for `G`).

## 3. Bounded trace generation

Input: formula `φ` with `k` propositions, bounds `P` (max prefix) and `Q`
(max period), number of wanted traces, candidate budget, time limit.

1. Letters are all `2^k` subsets of the propositions.
2. Lassos are enumerated **lazily** (Python generators, nothing is stored),
   shortest total length first, so the simplest examples appear first.
3. **Duplicate encodings are skipped.** `{p}·({p})^ω`, `({p},{p})^ω` and
   `({p})^ω` are the same infinite word. The *canonical* encoding is obtained
   by (a) shrinking the period to its primitive root (`(xyxy)` → `(xy)`) and
   (b) rotating the period backwards into the prefix while the last prefix
   letter equals the last period letter (`a·(ba)` → `(ab)`). This form is
   unique per word and never longer than any other encoding, so it lies
   within the same bounds; evaluating only canonical lassos therefore loses
   nothing and shows each infinite word at most once.
4. Each canonical lasso is evaluated once (O(N·|φ|)) and filed as satisfying
   or violating; `explore` collects both kinds in a single pass.
5. The search ends with one of three statuses per kind: **found** (enough
   traces), **exhausted** (whole bounded space checked), **stopped** (budget
   or time limit). Only "exhausted" allows the statement "no such lasso exists
   within these bounds".

**Search space.** `Σ_{a=0..P} Σ_{b=1..Q} 2^(k(a+b))` encodings, e.g. with
`k = 3`: 648 for `P=1,Q=2`; 42,632 for `P=2,Q=3`; 341,640 for `P=3,Q=3`.

**Why the distinction matters.** Evaluating one lasso is linear; searching all
bounded lassos is exponential in the bounds. And bounded search is not a
decision procedure: every satisfiable LTL formula has *some* lasso model, but
possibly longer than the chosen bounds (LTL satisfiability is PSPACE-complete),
so "exhausted with no result" never claims unsatisfiability.

## 4. Measured performance

`python -m ltl.benchmark` (formula `G(p -> F q) & p U (q | r)`):

| lasso length | evaluation time |
|---:|---:|
| 1,000 | ≈ 0.5 ms |
| 10,000 | ≈ 5 ms |
| 100,000 | ≈ 50 ms |

– linear, as predicted. Exhaustive search with 3 propositions grows from 8
encodings (`P=0,Q=1`) to 42,632 (`P=2,Q=3`, ≈ 0.8 s); at `P=3,Q=3` it hits the
default 200,000-candidate budget and correctly reports "stopped".
