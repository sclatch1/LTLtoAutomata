# Team tasks

Each assigned Python file starts with study notes. Everyone should be able to trace a property from the model through the automata product to a verdict and explain the shared types in `mc/structures.py`.

## Person 1 — Victor (model.py)

- [x] Define ProgramGraph
- [x] Unfold one program graph
- [x] Compose by interleaving
- [x] Keep reachable states
- [x] Label locations, en_i, last_i and deadlock. Warn and add terminal self-loops

## Person 2 — David (ltl.py)

- [x] Parse LTL
- [x] Rewrite to basic LTL
- [x] Compute closure
- [x] Enumerate elementary sets
- [x] Build the GNBA

## Person 3 — Azzam (automata.py)

- [x] Convert GNBA to NBA
- [x] Test a small hand-made GNBA
- [x] Match letters
- [x] Build TS × NBA
- [x] Keep only reachable product states

## Person 4 — Dmytro (search.py)

- [x] Check invariants by DFS
- [x] Recover a counterexample path
- [x] Implement nested DFS
- [x] Print lassos
- [x] Connect and verify the full CLI pipeline

## Person 5 — Marina (models, fairness.py, dot.py, tests)

- [x] Write all three models
- [x] Write properties
- [x] Implement --fair
- [x] Write optional Spot cross-check tests
- [x] Export DOT and prepare a demo
