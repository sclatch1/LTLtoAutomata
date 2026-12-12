# mc: a small explicit-state LTL model checker

Course project for Specification and Verification (University of Antwerp).
Book: Baier & Katoen, "Principles of Model Checking". Team of 5.

## Goal
Build a simple LTL model checker from scratch that every team member can explain.
Clarity beats speed. Each module is one algorithm from the book.

## Pipeline
    model file -> program graphs -> TS                          (ch. 2)
    LTL phi -> not phi -> basic LTL -> closure
            -> elementary sets -> GNBA                          (ch. 5)
            -> NBA (degeneralization)                           (ch. 4)
    product TS x NBA -> nested DFS                              (ch. 4)
    -> "HOLDS", or "VIOLATED" + lasso counterexample (prefix + loop)

## Layout
- `mc/structures.py`: shared data types. Do NOT change without telling the whole team.
- `mc/model.py`: program graphs, unfolding, interleaving, handshaking, reachable states (Person 1)
- `mc/ltl.py`: parser, rewrite to basic LTL, closure, elementary sets, GNBA, GPVW tableau (Person 2)
- `mc/automata.py`: GNBA -> NBA, product TS x NBA, on-the-fly check (Person 3)
- `mc/search.py`: invariant DFS, linear nested DFS, Tarjan SCC, shortest lasso (Person 4)
- `mc/fairness.py`: weak fairness formulas, `--fair` option (Person 5)
- `mc/dot.py`: multi-stage Graphviz DOT export and HOA export (Person 5)
- `mc/__main__.py`: command-line interface
- `models/`: semaphore.py, peterson.py, hyman.py, traffic_light.py, vending_machine.py, deadlock_demo.py, ex5_20.py, ping_pong_handshake.py
- `tests/`: pytest tests, mostly built from book exercises we solved by hand

## Shared data structures (mc/structures.py)
- `Prop = str`, `Letter = frozenset[Prop]` (the set of propositions that are true)
- `TS`: `states: set`, `init: set`, `trans: dict[state, set[state]]`,
  `label: dict[state, Letter]`, `ap: frozenset[Prop]`
- `NBA`: `states: set`, `init: set`, `trans: dict[tuple[state, Letter], set[state]]`,
  `accept: set`, `ap: frozenset[Prop]`
- `GNBA`: same as NBA, but `accept: list[set]` (one set per until-formula)
- LTL formulas are frozen dataclasses. Basic LTL only uses:
  `TrueF`, `AP(name)`, `Not(f)`, `And(f, g)`, `Next(f)`, `Until(f, g)`.
  Sugar (`F`, `G`, `|`, `->`, `false`) is only allowed in the parser output,
  and must be rewritten to basic LTL before building the closure.
- States must be hashable (use tuples and frozensets, never dicts or lists).

## Model files
A model file defines:
- `PROCESSES: list[ProgramGraph]`
- `INIT_VARS: dict[str, int]`

Guards are `lambda v: ...` returning bool. Actions are `lambda v: {**v, ...}`,
returning a NEW dict. In a TS state, variables are stored as `tuple(sorted(v.items()))`.

Labels of a TS state:
- the current location names (e.g. `wait0`, `crit1`)
- `en_<i>` if process i has an enabled edge, `last_<i>` if process i made the last move
  (both are needed for weak fairness)

Terminal states (no successor) get a self-loop and the label `deadlock`.
Print a warning when this happens.

## Book conventions we follow
- The product follows the book: initial states are <s0, q> with q in delta(q0, L(s0)).
  The transition <s,q> -> <s',q'> exists if s -> s' in TS and q' in delta(q, L(s')).
- GNBA from elementary sets: initial states = sets B with phi in B; one accepting set
  F_psi = {B | psi not in B or psi2 in B} per until-formula psi = psi1 U psi2;
  B' in delta(B, B & AP) iff the next rule and the until rule both hold.
- To check TS |= phi: build the NBA for NOT phi, build the product, and search for
  an accepting cycle with nested DFS. Cycle found = violated (the cycle is the counterexample).
- Fairness: check (fairness -> phi) instead of phi.
  Weak fairness for process i: `F G en_i -> G F last_i`.

## Commands
- `python -m mc states models/semaphore.py`: print the reachable states
- `python -m mc check models/hyman.py "G !(crit0 & crit1)"`
- `python -m mc check models/peterson.py "G (wait1 -> F crit1)" --fair`
- `python -m mc check ... --dot out.dot`: also write the counterexample as a DOT file
- `pytest -q`: run all tests

## Coding rules
- Python 3.11+. The `mc/` package uses the standard library ONLY.
- `pytest` for tests. Spot is optional: tests that need it use `pytest.importorskip("spot")`.
- Small functions, type hints, plain names. No clever tricks: someone must be able
  to explain every function on a slide.
- Every algorithm function has a docstring that names the book concept in plain words,
  e.g. "Elementary sets of the closure (book, chapter 5, LTL to GNBA)".
- Do not use any existing model-checking library inside `mc/`. Spot is ONLY used in tests,
  to cross-check our results.
- Do not change an expected value in a test to make it pass. If the code and a
  hand-solved exercise disagree, re-check both and write down the reason in the test.

## Known test values (from our hand solutions)
- Semaphore mutex (book Figure 3.6): 8 reachable states, mutual exclusion holds.
- Hyman (Exercise 2.10): mutual exclusion is VIOLATED.
- Exercise 5.17: psi = G(a <-> X !a) gives 6 elementary sets; the initial states are the 2 sets
  that contain phi; the only accepted words are ({a} {})^w and ({} {a})^w.
- Exercise 5.18: phi = (a & X a) U !a gives 5 elementary sets; Words(phi) = words starting with {}.
- Exercise 5.20: 11 elementary sets for the negated formula; TS does NOT satisfy phi.
- Peterson: mutual exclusion holds; G(wait1 -> F crit1) fails without fairness and
  holds with --fair.