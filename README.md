# mc — Explicit-State LTL Model Checker from Scratch

`mc` is a pure-Python explicit-state **Linear Temporal Logic (LTL)** model checker built from scratch using only the Python 3.11+ standard library. It was written for the *Specification and Verification* course (University of Antwerp), closely following Baier & Katoen, *Principles of Model Checking* (Chapters 2–5).

---

## 1. What This Program Does and Why It Exists

Testing runs a program on a few chosen inputs and hopes no bug hides in an untested schedule. When multiple concurrent processes run in parallel, bugs often depend on **one exact interleaving** — process B executing a single step right between two lines of process A.

An **explicit-state model checker** does not guess schedules:
1. It builds the **complete state graph** (`TS`, Transition System) of all reachable process locations, variable values, and scheduling interleavings.
2. It translates your LTL specification `phi` (for example, *"two processes are never in the critical section at the same time"*) into an automaton for the **negated** formula `!phi` (the set of all **bad** infinite runs).
3. It checks whether the model can produce at least one infinite execution accepted by that bad-behavior automaton (`TS × NBA`):
   - **Found a cycle (`VIOLATED`):** the property is false, and `mc` prints and draws an exact **counterexample lasso** (finite `Prefix` followed by an infinitely repeating `Loop`).
   - **No accepting cycle exists (`HOLDS`):** **every** reachable infinite path of the model satisfies `phi`.

Because `mc` relies only on the Python standard library (with zero third-party model-checking dependencies inside `mc/`), every step from program graph to counterexample is small enough to inspect line by line and export visually via Graphviz.

---

## 2. Quick Start

Run commands from the repository root with Python 3.11+.

> **Security note:** Model files (`models/*.py`) execute arbitrary Python via `runpy`. Only run trusted model files.

```sh
# 1. Inspect the reachable Transition System of a model
python -m mc states models/semaphore.py --verbose --dot sem_ts.dot

# 2. Check mutual exclusion on Semaphore (HOLDS) and Hyman (VIOLATED)
python -m mc check models/semaphore.py "G !(crit0 & crit1)"
python -m mc check models/hyman.py "G !(crit0 & crit1)" --short --dot out.dot --dot-dir slides_demo/hyman

# 3. Check Peterson's algorithm: mutex HOLDS, starvation needs --fair
python -m mc check models/peterson.py "G !(crit0 & crit1)"
python -m mc check models/peterson.py "G (wait1 -> F crit1)"
python -m mc check models/peterson.py "G (wait1 -> F crit1)" --fair

# 4. Print step-by-step intermediate tables (closure, elementary sets, sizes)
python -m mc check models/ping_pong_handshake.py "G (wait <-> busy)" --explain

# 5. Alternative translators and search algorithms
python -m mc check models/traffic_light.py "G !green" --gpvw --algo tarjan
python -m mc check models/hyman.py "!(crit0 & crit1)" --invariant --explain
```

If Graphviz (`dot`) is installed, render any `.dot` file to SVG:

```sh
dot -Tsvg out.dot -o out.svg
```

---

## 3. CLI Reference

Two subcommands exist under `python -m mc`:

### `python -m mc states MODEL [options]`
Builds and prints the reachable Transition System `TS` of `MODEL`:
- `-v`, `--verbose`: prints each state `s0`, `s1`, ... with `[init]` tag, atomic proposition labels, and sorted outgoing edges.
- `--dot FILE`: exports the Transition System to Graphviz DOT.

### `python -m mc check MODEL FORMULA [options]`
Checks whether `MODEL` satisfies `FORMULA` (`HOLDS` or `VIOLATED`). Normal checks exit with status `0`; invalid formulas, invalid models, or I/O errors exit with status `1`. Unknown atomic propositions in `FORMULA` (names not present in `ts.ap`) emit a warning to `stderr` so typos like `crit2` do not silently verify vacuously.

- `--fair`: wraps `FORMULA` in weak fairness assumptions over all processes before checking.
- `--algo {ndfs,tarjan,shortest,on_the_fly}` (default: `ndfs`): selects the emptiness-check algorithm.
- `--short`: shorthand for `--algo shortest` (overrides `--algo`).
- `--tableau {elementary,gpvw}` (default: `elementary`): selects the LTL-to-GNBA translator.
- `--gpvw`: shorthand for `--tableau gpvw` (overrides `--tableau`).
- `--invariant`: checks a state invariant directly via single-pass DFS (Chapter 3) without building automata; rejects formulas containing temporal operators outside a top-level `G`, and cannot be combined with `--fair`.
- `--explain`: prints human-readable summaries of the TS, basic LTL formula, closure / elementary sets (`elementary` mode), GNBA, NBA, Product, and emptiness verdict.
- `--dot FILE`: when `VIOLATED`, writes the counterexample lasso (`write_dot`) or invariant failure path (`write_path_dot`) to `FILE`.
- `--dot-dir DIR`: writes every stage diagram (`00_processes.dot` .. `05_counterexample.dot`, or `02_invariant_path.dot` for `--invariant`) into `DIR`.

---

## 4. How the Verification Pipeline Works (Step by Step)

```text
  model.py (ProgramGraphs + INIT_VARS + optional SYNC_ACTIONS)
     │
     ▼  [mc/model.py] compose(): unfold interleaving + handshaking, detect deadlocks
  Transition System (TS)
     │
     │     LTL formula phi  ──► [optional --fair]  (GF(!en_0|last_0) & ...) -> phi
     │                               │
     │                               ▼  [mc/ltl.py] parse -> negate (!phi) -> basic()
     │                          Basic LTL (!phi)
     │                               │
     │            ┌──────────────────┴──────────────────┐
     │            ▼ [default]                           ▼ [--gpvw]
     │     gnba(): Elementary Sets (Ch. 5)      gpvw(): GPVW Tableau (1995)
     │            └──────────────────┬──────────────────┘
     │                               ▼  [mc/automata.py] degeneralize()
     │                             NBA (single acceptance set)
     ▼                               │
  Product Exploration:  TS × NBA  ◄──┘  [mc/automata.py] product() / on_the_fly_check()
     │
     ▼  [mc/search.py] nested_dfs / tarjan_emptiness / shortest_lasso / on_the_fly_check
  Accepting Cycle Found?
     ├── No  ──►  HOLDS
     └── Yes ──►  VIOLATED  +  Lasso Counterexample (Prefix + repeating Loop)
```

*(When `--invariant` is used, `mc` skips LTL-to-automata translation and runs a single-pass DFS `invariant_path()` directly on `TS`.)*

### Step 1: Program Graphs to Transition System (`mc/model.py`)
- Each process is a `ProgramGraph(locations, initial, edges)` with 4-tuple edges `(src, guard, action, dst)` or 5-tuple labeled edges `(src, label, guard, action, dst)`.
- `compose()` unfolds all processes from `INIT_VARS` by BFS over reachable states:
  - **Asynchronous interleaving:** any edge whose label is `None` (or not listed in `SYNC_ACTIONS`) can fire independently while other processes stay put.
  - **Synchronous handshaking:** any action name in `SYNC_ACTIONS` can fire **only** when every process that defines an edge with that label participates simultaneously, executing their guards on the current state and chaining their actions in process index order.
- Each `ModelState` is a 3-tuple `(locations, sorted_var_pairs, last_mover)`:
  - `locations`: tuple of current location strings across processes, e.g. `('wait0', 'idle1')`.
  - `sorted_var_pairs`: sorted `(name, value)` pairs, e.g. `(('sem', 1),)`.
  - `last_mover`: `None` in initial states, process index `i` after an interleaved step, or a tuple `(i, j, ...)` after a synchronous handshake.
- **Why `last_mover` is part of the state:** Weak fairness depends on `last_i` (*"process `i` just moved"*). Including `last_mover` inside the state makes `last_i` a well-defined state proposition. That is why `models/semaphore.py` has 8 `(locations, sem)` book configurations (Baier & Katoen Figure 3.6) but 15 TS states once distinct `last_mover` histories are tracked.
- **State labels (`labels()`):** Every TS state is labeled with:
  1. all current process location names (e.g. `wait0`, `crit1`);
  2. `en_i` for every process `i` that has at least one enabled edge from that state;
  3. `last_i` if process `i` participated in the transition that entered this state;
  4. `deadlock` if no outgoing transition is enabled at all (in which case `mc` emits a `UserWarning` and adds a self-loop so all executions remain infinite, matching Chapter 2 semantics).

### Step 2: Parsing and Rewriting LTL (`mc/ltl.py`)
`parse()` tokenizes and builds a `Syntax` tree using exact operator precedence (tightest to loosest):
1. Unary (prefix, precedence `6`): `!` (not), `X` (next), `F` (eventually), `G` (always)
2. `U` (until, binary, precedence `5`, **right-associative**)
3. `&` (and, precedence `4`, left-associative)
4. `|` (or, precedence `3`, left-associative)
5. `->` (implies, precedence `2`, **right-associative**)
6. `<->` (iff, precedence `1`, left-associative)
- Atomic propositions are identifiers (`[A-Za-z_]\w*`, except `U`); `true` and `false` are boolean constants.

Next, `negate(basic(tree))` converts the formula into core **basic LTL** (`TrueF`, `AP`, `Not`, `And`, `Next`, `Until`) and negates it (`!phi`):
- `false -> !true`
- `F a -> true U a`
- `G a -> !(true U !a)`
- `a | b -> !(!a & !b)`
- `a -> b -> !(a & !b)`
- `a <-> b -> (!(a & !b) & !(b & !a))`

Why negate first? Checking that *every* execution satisfies `phi` is equivalent to checking that *no* execution satisfies `!phi`.

### Step 3: Translating `!phi` into a GNBA (`mc/ltl.py`)
A **GNBA (Generalized Nondeterministic Büchi Automaton)** accepts an infinite word of letters `AP_0, AP_1, ...` iff some run starts in `init` and visits **every** acceptance set `F_0, F_1, ..., F_{k-1}` infinitely often. `mc` implements two independent translators:

1. **Elementary Sets (`gnba()`, default, Baier & Katoen Ch. 5):**
   - Computes `closure(!phi)` (all subformulas and their complements).
   - Builds maximally consistent sets `B` bottom-up (`elementary()`): `true in B`, `!psi in B iff psi not in B`, `(a & b) in B iff a in B and b in B`, `(a U b) in B` if `b in B` and not if `a not in B` and `b not in B` (when `a in B` and `b not in B`, it branches on both choices).
   - Initial states: all `B` containing `!phi`.
   - Acceptance sets: one set `F_u = {B | u not in B or u.g in B}` per `Until` subformula `u = u.f U u.g` so an `Until` obligation cannot remain unfulfilled forever.
   - Transitions `(B, B & AP) -> B'`: `B'` must agree with every `X f` (`(X f in B) iff (f in B')`) and every `Until` expansion rule (`(f U g in B) iff (g in B or (f in B and f U g in B'))`).
   - During model checking, `letters = set(ts.label.values())` restricts candidate letters to proposition combinations actually observed in `TS`, avoiding a full `2^|AP|` explosion.

2. **GPVW On-the-Fly Tableau (`gpvw()`, `--gpvw` / `--tableau gpvw`, Gerth–Peled–Vardi–Wolper 1995):**
   - Pushes negations down to atoms (`_nnf`) using De Morgan rules and `!(a U b) ≡ !a R !b`.
   - Expands only the obligations needed from `!phi` using tableau branching (`(new, old, nxt)`), keeping states as `(old, nxt)` pairs rather than enumerating all combinations of `closure(!phi)`.
   - Produces one acceptance set per `Until` formula just like `gnba()`. Both translators are cross-checked for exact language equivalence against Spot (`tests/test_spot.py`).

### Step 4: GNBA to NBA & Synchronous Product (`mc/automata.py`)
- **`degeneralize(gnba)`:** A GNBA can have `k > 1` acceptance sets, whereas cycle-search algorithms check a single accepting set. `degeneralize` clones the GNBA into `k` round-robin layers `(q, 0), ..., (q, k-1)`: whenever a transition leaves a state `q` belonging to `F_i`, it advances to layer `(i + 1) % k`; otherwise it stays in layer `i`. Only `(q, 0)` with `q in F_0` is accepting in the resulting **NBA**. Because hitting `(q, 0) in F_0` repeatedly forces transitions through `0 -> 1 -> ... -> k-1 -> 0`, every `F_i` is visited infinitely often. (If the GNBA has zero `Until` formulas, every state in layer `0` is accepting.)
- **`product(ts, nba)`:** Follows the exact Baier & Katoen Ch. 4 convention where automaton edges read the **entry state's label**:
  - Initial pairs: `(s_0, r)` where `s_0 in ts.init`, `q_0 in nba.init`, and `r in nba.trans[(q_0, L(s_0) & nba.ap)]`.
  - Transitions: `(s, q) -> (s', q')` exists iff `s' in ts.trans[s]` and `q' in nba.trans[(q, L(s') & nba.ap)]`.
  - Accepting pairs: `(s, q)` where `q in nba.accept`.
  An accepting cycle in `TS × NBA` projects directly onto an infinite execution of `TS` that satisfies `!phi` (meaning `phi` is violated).

### Step 5: Checking Emptiness & Reading Counterexamples (`mc/search.py`, `mc/automata.py`)
Five checking modes are provided:

| Flag | Function | How it works | When to use |
| :--- | :--- | :--- | :--- |
| `--algo ndfs` *(default)* | `search.nested_dfs` | Linear-time two-phase Nested DFS (Ch. 4): outer DFS pops in post-order; when popping an accepting state, inner DFS searches back to any node still on the outer stack. | Standard general-purpose LTL verification. |
| `--algo tarjan` | `search.tarjan_emptiness` | Recursive Tarjan SCC decomposition; looks for any nontrivial SCC containing an accepting state, then extracts a BFS lasso inside that SCC. | Demonstrating SCC-based verification. |
| `--short` / `--algo shortest` | `search.shortest_lasso` | Finds all cyclic SCCs with accepting states, computes BFS prefix distances from `init`, and runs bounded BFS inside SCCs to return a counterexample with **minimum total edges**. | Best for demos, slides, and readable traces. |
| `--algo on_the_fly` | `automata.on_the_fly_check` | Runs `_nested_dfs` while computing `(s, q)` successors lazily on demand (without pre-materializing the full `TS × NBA` graph). | Large products or early counterexample discovery. |
| `--invariant` | `search.invariant_path` | Single-pass DFS directly on `TS` testing a pure propositional state formula (accepts `P` or `G P` where `P` has no temporal operators). | Fast safety invariant checks without automata. |

**How to read a `VIOLATED` counterexample:**
A finite machine cannot print infinitely many lines, so infinite bad executions are represented as a **lasso**:
1. Run every state in `Prefix:` once, starting from the initial state.
2. Then enter `Loop (repeat):` — notice the first and last states of `Loop (repeat):` are identical (and match the last state of `Prefix:`). Repeat the transition sequence inside `Loop (repeat):` forever.

For `--invariant`, violations print a finite `Path:` ending at the state that violates the invariant.

### Step 6: Weak Fairness (`mc/fairness.py`, `--fair`)
In pure asynchronous interleaving, a scheduler is allowed to execute process 0 forever while process 1 waits at its `wait1 -> crit1` edge forever. Without fairness, liveness properties like `G (wait1 -> F crit1)` fail even in correct protocols (like Peterson's algorithm).

When `--fair` is passed, `weak_fairness(tree, process_count)` transforms `phi` into:

```text
(G F (!en_0 | last_0) & G F (!en_1 | last_1) & ... & G F (!en_{k-1} | last_{k-1})) -> phi
```

- Notice why `G F (!en_i | last_i)` is used instead of `F G en_i -> G F last_i`: both mean **weak fairness** (*"if process `i` stays continuously enabled from some point on, it must execute infinitely often"*), because `!(F G en_i -> G F last_i) ≡ (F G en_i & F G !last_i)` and `!G F (!en_i | last_i) ≡ F G (en_i & !last_i) ≡ F G en_i & F G !last_i` — they are logically equivalent, while `G F (!en_i | last_i)` produces fewer `Until` subformulas and smaller automata.
- **Process fairness vs internal choice:** Weak fairness schedules *enabled processes* fairly; it does **not** force a single process to pick every nondeterministic branch. For example, in `models/vending_machine.py`, the property `G (idle -> F beer)` still fails even with `--fair` because the single process stays scheduled (`last_0`) while choosing `"soda"` every time instead of `"beer"`.

---

## 5. Visualization Exports (`mc/dot.py`)

Using `--dot-dir DIR` writes all intermediate Graphviz graphs for a run into `DIR`:
- `00_processes.dot` — each `ProgramGraph` side by side (`subgraph cluster_i`), omitted if the model defines `TRANSITION_SYSTEM` directly (`ex5_20.py`).
- `01_ts.dot` — full Transition System (`init` in green with incoming point arrow, `deadlock` in red, locations + variables + `last` + extra labels).
- `02_gnba.dot` — GNBA states (`init` with `peripheries=2`, `[F0, F1, ...]` tags, full acceptance in green, partial acceptance in blue).
- `03_nba.dot` — degeneralized NBA (`doublecircle` in green for accepting states `(q, #round)`).
- `04_product.dot` — `TS × NBA` pairs (if violated: **blue** loop, **orange** prefix, grayed-out background states/edges; if holds: green `doublecircle` for accepting pairs).
- `05_counterexample.dot` — unrolled lasso trace top-to-bottom (`Prefix` in orange from green initial state, `Loop` in blue).
- `02_invariant_path.dot` — written instead of stages `02..05` when running `--invariant` on a violated safety property (final violating state highlighted in red).

`mc/dot.py` also implements `to_hoa(nba)`, exporting any NBA in **HOA v1** format (`HOA: v1`, explicit transitions, state acceptance) for automated language-equivalence verification with Spot.

Pre-generated slide `.dot` and `.svg` examples live in `slides_demo/`.

---

## 6. Included Models (`models/`)

| Model | Type & Processes | TS States (Trans) | Key Concept & Verified Properties |
| :--- | :--- | :--- | :--- |
| `models/semaphore.py` | 2 processes (`sem=1`) | 15 (26) | Binary semaphore mutex: 8 `(locs, sem)` book configs = 15 TS states with `last_mover`. `G !(crit0 & crit1)` **HOLDS**. |
| `models/hyman.py` | 2 processes (`flag0,flag1,turn`) | 51 (94) | Classic buggy mutex (Baier & Katoen Ex. 2.10): reading `flag_other` and setting `turn` are not atomic. `G !(crit0 & crit1)` **VIOLATED** (`Prefix` + `Loop`). |
| `models/peterson.py` | 2 processes (`flag0,flag1,turn`) | 37 (90) | Correct mutex + starvation case study. `G !(crit0 & crit1)` **HOLDS**. `G (wait1 -> F crit1)` is **VIOLATED** without `--fair` and **HOLDS** with `--fair`. |
| `models/traffic_light.py` | 1 process, no vars | 4 (4) | Cyclic controller `red -> green -> yellow -> red` (`red` appears twice: `init` vs `last=0`). `G (red -> F green)` **HOLDS**; `G !green` **VIOLATED**. |
| `models/vending_machine.py` | 1 process (`coins=0`) | 6 (7) | Variable guard + nondeterministic branch (`soda` vs `beer`). `G (select -> X (soda \| beer))` **HOLDS**; `G (idle -> F beer)` **VIOLATED** even with `--fair`. |
| `models/deadlock_demo.py` | 1 process, no vars | 4 (5), 1 deadlock | Terminal `done` location triggers deadlock `UserWarning`, adds `"deadlock"` label + self-loop. `G !deadlock` and `F deadlock` both **VIOLATED**; `G (done -> deadlock)` **HOLDS**. |
| `models/ex5_20.py` | Raw `TRANSITION_SYSTEM` | 4 (6) | Baier & Katoen Exercise 5.20 (p. 307): 4-state hand-crafted TS (`AP = {a, b}`). `G (a -> (!b U (a & b)))` builds 11 GNBA states and is **VIOLATED**. |
| `models/ping_pong_handshake.py` | 2 processes + `SYNC_ACTIONS` | 4 (4) | Synchronous handshaking on `send_req` and `send_ack`. `G (wait <-> busy)` and `G (req -> F idle)` **HOLD** (under pure interleaving without sync, `G (wait <-> busy)` fails). |

---

## 7. Writing Your Own Model

Create a `.py` file under `models/` defining `INIT_VARS` and `PROCESSES` (plus optional `SYNC_ACTIONS`), or a standalone `TRANSITION_SYSTEM: TS`.

```python
from mc.model import ProgramGraph

INIT_VARS = {"x": 0}
# Optional: SYNC_ACTIONS = {"msg"}

p0 = ProgramGraph(
    locations={"start", "done"},
    initial="start",
    edges=[
        # (src, guard, action, dst)  or  (src, label, guard, action, dst)
        ("start", lambda v: v["x"] == 0, lambda v: {**v, "x": 1}, "done"),
    ],
)

PROCESSES = [p0]
```

**Three rules model files must obey:**
1. Guards take `dict[str, int]` and return `bool`.
2. Actions take `dict[str, int]` and **must return a new dictionary** (e.g. `lambda v: {**v, "x": 1}` or `dict`), never mutate `v` in place (though `compose` defensively copies `env`, keeping actions pure avoids subtle bugs).
3. All `TS` states and labels must stay hashable (tuples and `frozenset`s only).

---

## 8. Repository Layout & Ownership

| Path | Role & Key Functions / Types | Owner |
| :--- | :--- | :--- |
| `mc/structures.py` | Shared immutable dataclasses: `TS`, `GNBA`, `NBA`, `TrueF`, `AP`, `Not`, `And`, `Next`, `Until`, `Formula`. | Shared |
| `mc/model.py` | `ProgramGraph`, `unpack_edge`, `unfold`, `interleave`, `handshake`, `compose`, `reachable`, `labels`. | Victor (Person 1) |
| `mc/ltl.py` | `parse`, `negate`, `basic`, `closure`, `elementary`, `gnba`, `gpvw`, `explain_ltl`, `syntax_atoms`, `eval_state_syntax`. | David (Person 2) |
| `mc/automata.py` | `degeneralize`, `match_letter`, `product`, `on_the_fly_check`. | Azzam (Person 3) |
| `mc/search.py` | `invariant`, `invariant_path`, `nested_dfs`, `tarjan_sccs`, `is_nontrivial`, `tarjan_emptiness`, `shortest_lasso`, `format_lasso`. | Dmytro (Person 4) |
| `mc/__main__.py` | `load_model`, `load`, `run_check`, `check`, CLI (`states` / `check` + all flags). | Dmytro (Person 4) |
| `mc/fairness.py` | `weak_fairness` (`G F (!en_i \| last_i)` conjunctions). | Marina (Person 5) |
| `mc/dot.py` | `write_program_graph_dot`, `write_processes_dot`, `write_ts_dot`, `write_gnba_dot`, `write_nba_dot`, `write_product_dot`, `write_dot`, `write_path_dot`, `to_hoa`. | Marina (Person 5) |
| `models/` | Mutual exclusion protocols and 5 standalone toy / exercise models. | Marina (Person 5) |
| `tests/` | `pytest` suites covering unit tests, textbook exercises, models, visualizations, and Spot. | Team |

See [TASKS.md](TASKS.md) for task breakdown and [AGENTS.md](AGENTS.md) for repository conventions.

---

## 9. Testing & Spot Cross-Checks

Run the core test suite in any Python 3.11+ environment with `pytest`:

```sh
pytest -v -rs
```

When `spot` Python bindings are not installed (for example on Windows), `tests/test_spot.py` is cleanly skipped via `pytest.importorskip("spot")` while the other 6 test files (`53` tests) run and pass.

To run **all 92 tests including Spot 2.17 cross-checks** (tested in WSL Ubuntu with `conda-forge` `spot`):

```sh
~/micromamba/envs/mc-spot/bin/pytest -v -rs
```

### What the test files cover
- `tests/test_algorithms.py`: LTL operator precedence & syntax error handling, multi-set GNBA degeneralization, entry-label product transitions, invariant DFS, nested DFS (including shared inner-visited non-anchor cycles), Tarjan SCCs, `on_the_fly_check`, `gpvw` vs `elementary`, `to_hoa`, `eval_state_syntax`.
- `tests/test_exercises.py`: hand-solved Baier & Katoen Chapter 5 exercises (Exercises 5.17, 5.18, 5.20: exact elementary-set counts, initial states, and accepted infinite words).
- `tests/test_model.py`: `ProgramGraph` unfolding, deadlock detection & warnings, shared variable guards, `last_mover` distinctions, synchronous handshaking vs blocking, reachability, pure-action safety.
- `tests/test_models.py`: Semaphore (`8` configs / `15` states), Hyman mutex failure, Peterson mutex & fairness-dependent starvation freedom.
- `tests/test_toys.py`: exact state counts, properties, counterexamples, and CLI runs on all 5 standalone toy models.
- `tests/test_visualizations.py`: formatting helpers, `explain_ltl`, all Graphviz DOT generators, `shortest_lasso`, CLI `--explain`, `--dot`, `--dot-dir`, `--invariant`, unknown-AP warnings, and deterministic outputs.
- `tests/test_spot.py`: full independent cross-checks against Spot — NBA language equivalence (`spot.are_equivalent` via HOA for both `elementary` and `gpvw` across 12 formulas) and full model-checking verdict agreement across all 8 models and all algorithms.
