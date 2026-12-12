# Team tasks

Each assigned Python file starts with study notes. Everyone should be able to trace a property from the model through the automata product to a verdict and explain the shared types in `mc/structures.py`.

## Person 1 — Victor (model.py)

- [x] Define ProgramGraph (`SimpleEdge` and `SyncEdge`)
- [x] Unfold one program graph
- [x] Compose by interleaving and synchronous handshaking (`compose`, `handshake`)
- [x] Keep reachable states
- [x] Label locations, en_i, last_i and deadlock. Warn and add terminal self-loops

## Person 2 — David (ltl.py)

- [x] Parse LTL and validate state invariants (`syntax_atoms`, `eval_state_syntax`)
- [x] Rewrite to basic LTL and format formulas (`format_formula`)
- [x] Compute closure and elementary sets
- [x] Build the GNBA (`gnba` elementary sets and `gpvw` tableau)
- [x] Print step-by-step LTL tables (`explain_ltl`)

## Person 3 — Azzam (automata.py)

- [x] Convert GNBA to NBA
- [x] Test a small hand-made GNBA
- [x] Match letters
- [x] Build TS × NBA (`product`) and lazy search (`on_the_fly_check`)
- [x] Keep only reachable product states

## Person 4 — Dmytro (search.py, __main__.py)

- [x] Check invariants by DFS (`invariant`, `invariant_path`, CLI `--invariant`)
- [x] Recover a counterexample path
- [x] Implement linear-time nested DFS (`nested_dfs`), Tarjan SCC (`tarjan_sccs`, `tarjan_emptiness`) and BFS `shortest_lasso`
- [x] Print lassos and step-by-step explanations (`--explain`)
- [x] Connect and verify the full CLI pipeline (`--algo`, `--gpvw`, `--dot-dir`, unknown-AP warnings)

## Person 5 — Marina (models, fairness.py, dot.py, tests)

- [x] Write mutex models (`semaphore`, `peterson`, `hyman`) and standalone toy models (`traffic_light`, `vending_machine`, `deadlock_demo`, `ex5_20`, `ping_pong_handshake`)
- [x] Write properties and unit/toy tests
- [x] Implement --fair
- [x] Export HOA (`to_hoa`) and full Spot cross-check tests (`spot.are_equivalent` + model checks)
- [x] Export multi-stage DOT (`ProgramGraph`, `TS`, `GNBA`, `NBA`, `TS × NBA`, path, lasso) and prepare slide SVGs
