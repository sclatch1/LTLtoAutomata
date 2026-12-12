# Team file review

Start with your section. Each assigned Python file has study notes at the top. Tick a box when you can explain the code and walk through an example.

## Everyone

- [ ] [README.md](README.md) — Run the demo and explain the full pipeline.
- [ ] [mc/structures.py](mc/structures.py) — Review the shared formulas, states, letters, TS, GNBA and NBA.
- [ ] [AGENTS.md](AGENTS.md) — Review the book conventions and expected results.

## Person 1 — Victor

- [ ] [mc/model.py](mc/model.py) — Explain program graphs, interleaving, handshaking (`compose`/`handshake`), BFS, labels and deadlocks.
- [ ] [tests/test_model.py](tests/test_model.py) — Trace a shared variable, last-mover labels, and handshake blocking/synchronization.
- [ ] [models/semaphore.py](models/semaphore.py) — Explain the eight configurations and 15 labelled states.

## Person 2 — David

- [ ] [mc/ltl.py](mc/ltl.py) — Trace parsing, rewriting, closure, elementary sets, `gnba`, `gpvw` tableau, and `explain_ltl`.
- [ ] [tests/test_exercises.py](tests/test_exercises.py) — Reproduce Exercises 5.17, 5.18 and 5.20.
- [ ] [tests/test_algorithms.py](tests/test_algorithms.py) — Review precedence, invalid formulas, `gpvw` and `to_hoa`.

## Person 3 — Azzam

- [ ] [mc/automata.py](mc/automata.py) — Explain the acceptance counter, letter matching, reachable `product` and lazy `on_the_fly_check`.
- [ ] [tests/test_algorithms.py](tests/test_algorithms.py) — Trace the two-set GNBA, initial-letter test and `on_the_fly` equivalence.
- [ ] [tests/test_exercises.py](tests/test_exercises.py) — Follow a repeating word through the product.

## Person 4 — Dmytro

- [ ] [mc/search.py](mc/search.py) — Explain invariant DFS, linear nested DFS, Tarjan SCC emptiness (`tarjan_emptiness`) and `shortest_lasso`.
- [ ] [mc/__main__.py](mc/__main__.py) — Trace `states` and `check` (`--explain`, `--dot-dir`, `--algo`, `--gpvw`, `--invariant`, unknown-AP warning).
- [ ] [tests/test_algorithms.py](tests/test_algorithms.py) — Reconstruct the example prefix, loop and Tarjan SCCs.

## Person 5 — Marina

- [ ] [models/semaphore.py](models/semaphore.py) — Explain atomic semaphore acquisition.
- [ ] [models/peterson.py](models/peterson.py) — Trace the flags, turn and starvation example.
- [ ] [models/hyman.py](models/hyman.py) — Demonstrate a mutual exclusion violation.
- [ ] [models/traffic_light.py](models/traffic_light.py), [models/vending_machine.py](models/vending_machine.py), [models/deadlock_demo.py](models/deadlock_demo.py), [models/ex5_20.py](models/ex5_20.py), [models/ping_pong_handshake.py](models/ping_pong_handshake.py) — Walk through the non-mutex toy demos on slides.
- [ ] [mc/fairness.py](mc/fairness.py) — Derive the weak fairness formula.
- [ ] [mc/dot.py](mc/dot.py) — Demonstrate multi-stage DOT exports (`ProgramGraph`, `TS`, `GNBA`, `NBA`, `TS × NBA`, lasso) and `to_hoa`.
- [ ] [tests/test_models.py](tests/test_models.py) & [tests/test_toys.py](tests/test_toys.py) — Explain every expected verdict and toy model count.
- [ ] [tests/test_visualizations.py](tests/test_visualizations.py) — Verify formatting, shortest lassos, DOT outputs and CLI flags.
- [ ] [tests/test_spot.py](tests/test_spot.py) — Explain the Spot NBA equivalence and model verification cross-checks.
