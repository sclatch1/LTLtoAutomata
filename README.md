# mc

A small explicit-state LTL checker for the University of Antwerp course, following Baier and Katoen, *Principles of Model Checking*, chapters 2–5.

Use Python 3.11+ from the repository root. The checker uses only the standard library. Model files execute Python, so use trusted files. With uv, run the following demo. Alternatively, activate your Python environment and omit `uv run`.

```sh
uv run pytest -q
uv run python -m mc states models/semaphore.py
uv run python -m mc check models/semaphore.py "G !(crit0 & crit1)"
uv run python -m mc check models/hyman.py "G !(crit0 & crit1)" --dot out.dot
uv run python -m mc check models/peterson.py "G !(crit0 & crit1)"
uv run python -m mc check models/peterson.py "G (wait1 -> F crit1)"
uv run python -m mc check models/peterson.py "G (wait1 -> F crit1)" --fair
```

Mutual exclusion holds for semaphore and Peterson. Hyman violates it because another process can move between checking a flag and writing turn. Read the counterexample prefix once and repeat the loop forever. With Graphviz installed, run `dot -Tsvg out.dot -o out.svg` to see the loop in blue.

Peterson allows a process to remain idle. Without fairness it can take every step while the other waits. Weak fairness rules out starving a continuously enabled process, so the final progress check holds.

## How it works

1. Interleave one enabled edge at a time. Store locations, sorted shared variables and the last mover. The semaphore has eight book configurations and 15 states with last-mover information.
2. Parse the property and negate it. From tightest to loosest, operators are unary `! X F G`, then `U`, `&`, `|`, `->`, and `<->`. Constants are `true` and `false`.
3. Build elementary sets for the closure. During model checking we only need letters present in the model. Each until formula contributes one acceptance set.
4. Track acceptance sets in round-robin order. Explore reachable model/automaton pairs, reading the initial label on entry.
5. Search for a reachable accepting cycle. A cycle witnesses a violation. The printed path omits automaton bookkeeping.

These explicit constructions suit small course examples. Spot cross-checks run only when its Python bindings are available. See TASKS.md for ownership and AGENTS.md for conventions. Discuss changes to structures.py with the whole team.
