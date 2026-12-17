# FILE: tests/test_algorithms.py (Marina)
#
# Unit test suite for the core verification pipeline:
#   1. LTL parser precedence and syntax validation (`ltl.py`)
#   2. GNBA -> NBA degeneralization with the acceptance counter (`automata.py`)
#   3. Product initialization and initial-letter alignment (`__main__.py` / `model.py`)
#   4. Invariant checking, Nested DFS, Tarjan SCC emptiness search (`search.py`)
#   5. DOT lasso back-edge rendering (`dot.py`)

import pytest

# Core modules under test
from mc import automata, dot, ltl, search

# High-level model checking entry point: returns None if TS |= phi, or a Lasso witness if not
from mc.__main__ import check

# Core formal structures: basic LTL AST nodes (AP, And, Next), GNBA, and Transition System (TS)
from mc.structures import AP, And, GNBA, Next, TS


def test_precedence():
    # Verify operator precedence: unary temporal `X` must bind tighter than binary `&`.
    # "a & X b" must parse as `a & (X b)`, NOT `(a & X) b` or `X (a & b)`.
    # `ltl.basic(...)` translates parsed Syntax into the minimal basic LTL AST.
    assert ltl.basic(ltl.parse("a & X b")) == And(AP("a"), Next(AP("b")))


# Parametrize runs this test 5 times with different malformed LTL inputs:
# - ""      : empty input
# - "(a"    : unclosed parenthesis
# - "a b"   : missing binary operator / stray trailing token
# - "a U"   : binary temporal operator missing its right operand
# - "a + b" : illegal / unrecognized operator token
@pytest.mark.parametrize("text", ["", "(a", "a b", "a U", "a + b"])
def test_invalid_formula(text):
    # Every malformed formula must raise ValueError instead of silently producing a broken AST.
    with pytest.raises(ValueError):
        ltl.parse(text)


def test_two_acceptance_sets():
    # Build a minimal hand-made Generalized NBA (GNBA) with 2 states and 2 acceptance sets:
    # - States Q = {0, 1}, initial Q_0 = {0}, alphabet AP = ∅ (only letter is `empty`)
    # - Transitions: 0 -> 1 and 1 -> 0 (a simple 2-cycle)
    # - Acceptance family F = [F_0, F_1] = [{0}, {1}]: a run must visit BOTH 0 and 1 infinitely often.
    empty = frozenset()
    graph = GNBA({0, 1}, {0}, {(0, empty): {1}, (1, empty): {0}},
                 [{0}, {1}], empty)

    # Degeneralize GNBA into an equivalent standard NBA (single acceptance set) using the
    # copy/counter construction (Baier & Katoen, Theorem 4.56): states become (q, i) with i in {0, 1}.
    nba = automata.degeneralize(graph)

    # Initial states live in copy 0: Q_0 × {0} = {(0, 0)}.
    assert nba.init == {(0, 0)}

    # Accepting states are F_0 in copy 0: F_0 × {0} = {(0, 0)}.
    assert nba.accept == {(0, 0)}

    # From (0, 0): state 0 IS in F_0 = {0}, so the counter advances 0 -> 1 while moving 0 -> 1.
    assert nba.trans[(0, 0), empty] == {(1, 1)}

    # From (1, 1): state 1 IS in F_1 = {1}, so the counter wraps (1 + 1) % 2 = 0 while moving 1 -> 0.
    assert nba.trans[(1, 1), empty] == {(0, 0)}

    # From (1, 0): state 1 is NOT in F_0 = {0}, so the counter stays at 0 while moving 1 -> 0.
    assert nba.trans[(1, 0), empty] == {(0, 0)}


def test_initial_letter_and_next():
    # Build a 2-state Transition System with a single infinite execution: 0 -> 1 -> 1 -> 1 -> ...
    # State 0 has label {"extra"} (so `a` is FALSE at step 0, plus an unrelated proposition "extra").
    # State 1 has label {"a"}     (so `a` is TRUE from step 1 onward).
    labels = {0: frozenset({"extra"}), 1: frozenset({"a"})}
    ts = TS({0, 1}, {0}, {0: {1}, 1: {1}}, labels, frozenset({"a", "extra"}))

    # Trace is: {"extra"}, {"a"}, {"a"}, ...
    # "!a & X a" holds at step 0 (`a` is false at 0, true at 1), so `check` returns None (no violation).
    # This also verifies that unrelated propositions ("extra") do not break alphabet projection.
    assert check(ts, ltl.basic(ltl.parse("!a & X a"))) is None

    # Plain "a" must FAIL at step 0 (returns a counterexample, not None).
    # Catches off-by-one bugs where the product TS × NBA skips checking the initial state's label L(s_0).
    assert check(ts, AP("a")) is not None


def test_search_and_dot(tmp_path):
    # Graph structure (initial state = 0):
    #   0 -> 1 <-> 2   (reachable stem + cycle {1, 2})
    #   3 -> 3         (UNREACHABLE self-loop!)
    edges = {0: {1}, 1: {2}, 2: {1}, 3: {3}}
    ts = TS(set(edges), {0}, edges, {s: frozenset() for s in edges}, frozenset())

    # Invariant `s != 3` MUST hold because state 3 is unreachable from initial state 0.
    assert search.invariant(ts, lambda s: s != 3)

    # Invariant `s != 2` fails; `invariant_path` must return the finite shortest path [0, 1, 2].
    assert search.invariant_path(ts, lambda s: s != 2) == [0, 1, 2]

    # Nested DFS with accepting set {0, 3} must return None:
    # - state 0 is reachable, but cannot reach itself (not on any cycle),
    # - state 3 is on a self-loop, but is NOT reachable from initial state 0.
    assert search.nested_dfs(ts, {0, 3}) is None

    # Nested DFS with accepting set {1} must find the lasso: prefix [0, 1], loop [1, 2, 1].
    witness = search.nested_dfs(ts, {1})
    assert witness == ([0, 1], [1, 2, 1])

    # Render the witness to a temporary DOT file (`tmp_path` is pytest's built-in temp directory).
    # Route nodes are n0(0), n1(1), n2(2) with loop entry at n1, so the loop-closing back-edge
    # must be `n2 -> n1`.
    output = tmp_path / "loop.dot"
    dot.write_dot(witness, output)
    assert "n2 -> n1" in output.read_text()


def test_tarjan_reachable_components():
    # Graph structure (initial states = {0, 5}):
    #   0 -> 1 <-> 2 -> 3 (with 3 -> 3 self-loop)   [reachable from 0]
    #   4 -> 4                                      [UNREACHABLE self-loop]
    #   5 (no outgoing edges)                       [reachable dead-end / trivial SCC]
    edges = {0: {1}, 1: {2}, 2: {1, 3}, 3: {3}, 4: {4}, 5: set()}
    ts = TS(set(edges), {0, 5}, edges, {s: frozenset() for s in edges}, frozenset())

    # Tarjan's SCC decomposition from reachable initial states {0, 5} must yield
    # exactly 4 SCCs: {0}, {1, 2}, {3}, {5} — and must NOT include unreachable {4}.
    groups = list(search.components(ts, {}))
    assert len(groups) == 4
    assert {frozenset(g) for g in groups} == set(map(frozenset, [{0}, {1, 2}, {3}, {5}]))

    # Accepting set {0, 4, 5} has NO valid accepting cycle:
    # - 0: reachable, trivial SCC without self-loop (cannot cycle),
    # - 4: has a self-loop, but is unreachable,
    # - 5: reachable initial state, dead end (no outgoing edges).
    assert search.tarjan(ts, {0, 4, 5}) is None

    # Accepting set {2}: lies in nontrivial multi-state SCC {1, 2} -> returns lasso ([0, 1, 2], [2, 1, 2]).
    assert search.tarjan(ts, {2}) == ([0, 1, 2], [2, 1, 2])

    # Accepting set {3}: lies in a 1-state SCC {3} WITH a self-loop (3 -> 3), which IS nontrivial!
    # Catches bugs that wrongly check `len(scc) > 1` instead of checking for a self-edge.
    assert search.tarjan(ts, {3}) == ([0, 1, 2, 3], [3, 3])
