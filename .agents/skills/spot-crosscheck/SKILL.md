.agents/skills/spot-crosscheck/SKILL.md

---
name: spot-crosscheck
description: Cross-check our LTL-to-automaton translation against the Spot library. Use when verifying that the NBA built by mc/ltl.py and mc/automata.py accepts the same language as Spot's automaton for the same formula.
---

# Cross-check our automata with Spot

Spot is only used in tests, never inside `mc/`.

## Setup
- Spot is not on PyPI. Install it with conda: `conda install -c conda-forge spot`.
- Tests that need Spot must start with `spot = pytest.importorskip("spot")`,
  so the test suite still runs on machines without Spot.

## Steps
1. Write the formula in our syntax. Our operators are G, F, X, U, !, &, |, ->,
   which Spot also understands, so the same string works for both.
2. Build OUR automaton for phi (not for !phi): parse, rewrite to basic LTL,
   build the GNBA, then degeneralize to an NBA.
3. Export our NBA to the HOA format (add `to_hoa(nba)` in `mc/dot.py` if it is missing):
   - `States:` count, one `Start:` line per initial state, `AP:` with the names in a fixed order
   - `Acceptance: 1 Inf(0)`, with state-based acceptance (`{0}` on accepting states)
   - each transition label is a full letter: for AP = [a, b] and letter {a}, the label is `[0&!1]`
4. Load both automata in the test:
   - `ours = spot.automaton(hoa_string)`
   - `theirs = spot.translate(formula, "BA")`
5. Compare them with `spot.are_equivalent(ours, theirs)`. If this name does not exist
   in the installed Spot version, check the Spot Python documentation for the
   equivalence check.
6. If they differ, ask Spot for a word accepted by one but not the other
   (e.g. by intersecting one with the complement of the other and taking an accepting
   run), and print it. That word is the bug report.

## Good formulas to test
`a U b`, `G F a`, `F G a`, `G (a -> F b)`, `G (a <-> X !a)` (Exercise 5.17),
`(a & X a) U !a` (Exercise 5.18).