# FILE: tests/test_exercises.py (Marina)
#
# Textbook verification tests from Baier & Katoen, Principles of Model Checking
# (Chapter 5, Exercises 5.17 and 5.20):
#   1. Exact elementary set counts in the LTL-to-GNBA tableau construction
#   2. Initial state selection for the GNBA of G(a <-> X !a)
#   3. Word-acceptance tests on ultimately periodic ω-words encoded as finite graphs
#   4. Full model-checking check of Exercise 5.20 (p. 307)

import pytest

from mc import automata, ltl, search
from mc.__main__ import check
from mc.structures import TS

# Textbook LTL formulas from Baier & Katoen, Exercise 5.17:
# - ALTERNATE: `a` must strictly flip value at every step (1010... or 0101...).
# - UNTIL:     `(a & X a) U !a` (surprisingly, logically equivalent to just `!a`!).
ALTERNATE = "G (a <-> X !a)"
UNTIL = "(a & X a) U !a"


# Verify that `ltl.elementary(ltl.closure(phi))` produces the exact textbook
# number of consistent elementary sets (GNBA states): 6 for ALTERNATE, 5 for UNTIL.
@pytest.mark.parametrize("text, size", [(ALTERNATE, 6), (UNTIL, 5)])
def test_elementary_sets(text, size):
    # Parse the formula and rewrite derived operators (G, <->) into basic LTL (True, !, &, X, U).
    phi = ltl.basic(ltl.parse(text))
    # Build the subformula closure cl(phi), filter to maximally consistent elementary sets,
    # and check the resulting state count.
    assert len(ltl.elementary(ltl.closure(phi))) == size


def test_517_initial_sets():
    # Build the GNBA directly for ALTERNATE = G (a <-> X !a).
    phi = ltl.basic(ltl.parse(ALTERNATE))
    graph = ltl.gnba(phi)

    # Out of the 6 elementary sets, exactly 2 contain `phi` itself:
    # one starting with `a` true (and `X !a` true), one starting with `a` false (and `X !a` false).
    assert len(graph.init) == 2

    # By Theorem 5.37 (GPVW / Baier & Katoen), the initial states of the GNBA
    # are precisely all elementary sets B in Q such that phi ∈ B.
    assert graph.init == {state for state in graph.states if phi in state}


# Test membership of 9 ultimately periodic ω-words in L(NBA(phi)).
# Each tuple is: (formula, bitstring, loop_entry_index, expected_accepted).
# Example: ("001", 1) encodes the infinite word 0(01)^ω = 0010101...
@pytest.mark.parametrize("text, bits, repeat_from, accepted", [
    (ALTERNATE, "10", 0, True),     # (10)^ω = 101010...  -> alternates everywhere (True)
    (ALTERNATE, "01", 0, True),     # (01)^ω = 010101...  -> alternates everywhere (True)
    (ALTERNATE, "00", 0, False),    # (00)^ω = 000000...  -> never flips (False)
    (ALTERNATE, "11", 0, False),    # (11)^ω = 111111...  -> never flips (False)
    (ALTERNATE, "001", 1, False),   # 0(01)^ω = 001010... -> fails at step 0: 0 followed by 0 (False)
    (UNTIL, "0", 0, True),          # 0^ω = 0000...       -> !a holds immediately at step 0 (True)
    (UNTIL, "01", 1, True),         # 0(1)^ω = 0111...    -> !a holds immediately at step 0 (True)
    (UNTIL, "1", 0, False),         # 1^ω = 1111...       -> !a never holds (False)
    (UNTIL, "10", 1, False),        # 1(0)^ω = 1000...    -> at step 0, a=1 needs X a=1, fails (False)
])
def test_example_word(text, bits, repeat_from, accepted):
    # STEP 1: Encode the single infinite word as a deterministic finite Transition System
    # (a lasso graph). Each character index 0..len(bits)-1 is one state.
    states = set(range(len(bits)))

    # Chain each state `i` to `i + 1`, then redirect the last state back to `repeat_from`
    # so the sole infinite execution generates bits[0..repeat_from-1] (bits[repeat_from..])^ω.
    edges = {i: {i + 1} for i in states}
    edges[len(bits) - 1] = {repeat_from}

    # Label state `i` with {"a"} if bits[i] == "1", otherwise ∅ (meaning !a).
    labels = {i: frozenset({"a"} if bits[i] == "1" else set()) for i in states}
    ts = TS(states, {0}, edges, labels, frozenset({"a"}))

    # STEP 2: Build the NBA for `phi` ITSELF (not negated!).
    # Because `ts` has only one infinite trace w, the product TS × NBA has an accepting
    # lasso iff w ∈ L(NBA(phi)), i.e., iff w |= phi.
    phi = ltl.basic(ltl.parse(text))
    nba = automata.degeneralize(ltl.gnba(phi))
    product, accepting = automata.product(ts, nba)

    # STEP 3: Check non-emptiness of the product via Nested DFS and compare to `accepted`.
    assert (search.nested_dfs(product, accepting) is not None) == accepted


def test_520():
    # Baier & Katoen, Exercise 5.20, p. 307.
    # 4-state Transition System with AP = {"a", "b"} and initial state 0:
    #   0 (∅) -> {1, 3},  1 ({b}) -> {2},  2 ({a, b}) -> {3},  3 ({a}) -> {0, 2}
    labels = {0: frozenset(), 1: frozenset("b"),
              2: frozenset("ab"), 3: frozenset("a")}
    edges = {0: {1, 3}, 1: {2}, 2: {3}, 3: {0, 2}}
    ts = TS(set(labels), {0}, edges, labels, frozenset("ab"))

    # Property: "Whenever `a` holds, `b` remains false until both `a` and `b` hold."
    phi = ltl.basic(ltl.parse("G (a -> (!b U (a & b)))"))

    # Verify the hand-solved elementary set count for the NEGATED property ¬phi:
    # ¬phi ≡ F (a & !(!b U (a & b))) has exactly 11 elementary sets.
    assert len(ltl.elementary(ltl.closure(ltl.negate(phi)))) == 11

    # Verify that TS VIOLATES phi (`check` returns a counterexample lasso, not None).
    # Example failing trace: (0 -> 3)^ω = ∅, {a}, ∅, {a}, ... (after {a}, {a,b} never occurs)
    # or 0 -> 3 -> 0 -> 1 -> 2 -> ... (after {a}, state 1 sets `b` without `a`!).
    assert check(ts, phi) is not None
