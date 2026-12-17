# FILE: tests/test_model.py (Marina)
#
# Unit test suite for `mc/model.py` — Program Graphs, unfolding into Transition
# Systems, interleaving, synchronous handshaking, reachability pruning, and
# input/mutation safety.
#
# Key state representation in an unfolded Transition System (TS):
#   state = (locations_tuple, sorted_vars_tuple, last_mover)
# where:
#   - locations_tuple   : tuple of each process's current control location
#   - sorted_vars_tuple : canonical sorted tuple of (var_name, value) pairs
#   - last_mover        : None (at start), int `i` (after process i stepped),
#                         or tuple `(i, j)` (after a handshake between i and j)

import pytest

from mc.model import ProgramGraph, compose, handshake, interleave, reachable, unfold
from mc.structures import TS


def test_unfold_branches_and_deadlocks():
    # Single-process ProgramGraph with:
    # - nondeterministic branching from "a" (two enabled edges: x := 1 or x := 2),
    # - an unreachable location "unused" (should never appear in the unfolded TS),
    # - terminal location "b" with no outgoing edges (deadlock).
    graph = ProgramGraph({"a", "b", "unused"}, "a", [
        ("a", lambda v: True, lambda v: {**v, "x": 1}, "b"),
        ("a", lambda v: True, lambda v: {**v, "x": 2}, "b"),
    ])

    # Unsorted initial valuation dict — unfolding must canonicalize key order
    # ("x" before "z") and must NOT mutate the caller's dict.
    initial = {"z": 3, "x": 0}

    # Unfolding reaches two distinct deadlocking states (x=1 and x=2), so it must
    # emit 2 UserWarnings matching "Deadlock" and complete each with a self-loop.
    with pytest.warns(UserWarning, match="Deadlock") as warnings:
        ts = unfold(graph, initial)
    assert len(warnings) == 2

    # Initial state has sorted variables and `last_mover = None`.
    start = (("a",), (("x", 0), ("z", 3)), None)
    assert ts.init == {start}
    # At `start`, process 0 is at "a" and has an enabled move (`en_0`), with no `last_0` yet.
    assert ts.label[start] == {"a", "en_0"}

    # Branching produces two distinct successor states at location "b" with `last_mover = 0`.
    ends = {(("b",), (("x", x), ("z", 3)), 0) for x in (1, 2)}
    assert ts.states == ends | {start}
    assert ts.trans[start] == ends

    # Deadlock completion (Principles of Model Checking, Ch. 2 / LTL requires infinite paths):
    # each terminal state gets a self-loop `end -> end` and the atomic proposition `"deadlock"`.
    for end in ends:
        assert ts.trans[end] == {end}
        assert ts.label[end] == {"b", "last_0", "deadlock"}

    # Confirm the caller's original `initial` dictionary was not modified.
    assert initial == {"z": 3, "x": 0}


def test_shared_guard_changes_after_other_process_moves():
    # Two 1-location processes alternating via a shared guard on `turn`:
    # - P0 can move iff turn == 0, setting turn := 1.
    # - P1 can move iff turn == 1, setting turn := 0.
    first = ProgramGraph({"a"}, "a", [
        ("a", lambda v: v["turn"] == 0, lambda v: {"turn": 1}, "a"),
    ])
    second = ProgramGraph({"b"}, "b", [
        ("b", lambda v: v["turn"] == 1, lambda v: {"turn": 0}, "b"),
    ])

    ts = interleave([first, second], {"turn": 0})

    # Unpack the single deterministic chain: start -> after_first -> after_second -> after_first...
    start, = ts.init
    after_first, = ts.trans[start]
    after_second, = ts.trans[after_first]

    # Note: `after_second` has the same location ("a", "b") and variable (`turn=0`) as `start`,
    # EXCEPT `last_mover` is 1 instead of None — and its next step loops back to `after_first`!
    assert ts.trans[after_second] == {after_first}

    # Check how `en_i` and `last_i` flip as `turn` changes:
    # - At `start` (turn=0, last=None): only P0 is enabled.
    assert ts.label[start] == {"a", "b", "en_0"}
    # - After P0 moves (turn=1, last=0): P0's guard becomes False, P1's becomes True.
    assert ts.label[after_first] == {"a", "b", "en_1", "last_0"}
    # - After P1 moves (turn=0, last=1): P1's guard becomes False, P0's becomes True again.
    assert ts.label[after_second] == {"a", "b", "en_0", "last_1"}

    # Sanity check: every state label is a subset of the TS's declared AP set.
    assert all(letter <= ts.ap for letter in ts.label.values())


def test_both_enabled_moves_keep_distinct_histories():
    # Two identical processes, each with a single always-enabled self-loop `a -> a` and no variables.
    graph = ProgramGraph({"a"}, "a", [("a", lambda v: True, dict, "a")])
    ts = interleave([graph, graph], {})

    start, = ts.init
    # Both processes are enabled at the start.
    assert ts.label[start] == {"a", "en_0", "en_1"}

    # Even though locations ("a", "a") and variables () NEVER change, moving P0 vs. moving P1
    # produces two DISTINCT states with `last_mover = 0` and `last_mover = 1`.
    assert ts.trans[start] == {(("a", "a"), (), i) for i in (0, 1)}

    # Total reachable states = 3: `start` (last=None), after-P0 (last=0), after-P1 (last=1).
    assert len(ts.states) == 3


def test_reachable_from_all_initial_states():
    # Hand-built TS with TWO initial states {0, 2}:
    # - 0 <-> 1 (reachable cycle)
    # - 2       (reachable initial dead-end with no outgoing transitions)
    # - 3 -> 3  (UNREACHABLE self-loop — must be pruned)
    states = {0, 1, 2, 3}
    ts = TS(states, {0, 2}, {0: {1}, 1: {0}, 3: {3}},
            {s: frozenset() for s in states}, frozenset())

    result = reachable(ts)

    # Only states reachable from {0, 2} remain, and label keys match the pruned state set.
    assert result.states == result.label.keys() == {0, 1, 2}
    # Dead-end initial state `2` is preserved with an explicit empty successor set.
    assert result.trans == {0: {1}, 1: {0}, 2: set()}
    assert result.init == {0, 2}
    # `reachable` returns a new TS without mutating the original `ts`.
    assert 3 in ts.states


def test_invalid_locations():
    # ProgramGraph constructor validation checks:
    # 1. Initial location "b" is not in the location set {"a"}.
    with pytest.raises(ValueError, match="initial"):
        ProgramGraph({"a"}, "b", [])
    # 2. Edge target "b" is not in the location set {"a"}.
    with pytest.raises(ValueError, match="edge"):
        ProgramGraph({"a"}, "a", [("a", lambda v: True, dict, "b")])
    # 3. Edge tuple must have 4 elements (src, guard, effect, dst) for unlabeled edges
    #    or 5 elements (src, action, guard, effect, dst) for action-labeled edges.
    with pytest.raises(ValueError, match="4 or 5"):
        ProgramGraph({"a"}, "a", [("a", lambda v: True, "a")])  # type: ignore[list-item]


def test_handshake_blocks_when_partner_not_ready():
    # Both processes reference action "go" (which is in the sync set),
    # so "go" MUST execute synchronously by both processes together.
    # However, p0 starts at "a" (ready for "go"), while p1 starts at "x" (needs "y" for "go").
    p0 = ProgramGraph({"a", "b"}, "a", [("a", "go", lambda v: True, dict, "b")])
    p1 = ProgramGraph({"x", "y"}, "x", [("y", "go", lambda v: True, dict, "x")])

    # Neither process can move alone -> immediate deadlock at the initial state.
    with pytest.warns(UserWarning, match="Deadlock"):
        ts = handshake([p0, p1], {}, {"go"})

    start, = ts.init
    assert len(ts.states) == 1
    assert ts.trans[start] == {start}
    # Neither `en_0` nor `en_1` is present because the synchronized move is blocked.
    assert ts.label[start] == {"a", "x", "deadlock"}


def test_handshake_synchronizes_and_mixes_with_interleaving():
    # Mixed composition (sync set = {"sync"}):
    # - p0 has an internal interleaving step (action=None) incrementing `step`,
    #   followed by a synchronized "sync" step guarded by `step >= 1` setting `a := 1`.
    # - p1 waits for "sync" and sets `b := 2`.
    p0 = ProgramGraph({"idle", "ready", "done"}, "idle", [
        ("idle", None, lambda v: True, lambda v: {**v, "step": v["step"] + 1}, "ready"),
        ("ready", "sync", lambda v: v["step"] >= 1, lambda v: {**v, "a": 1}, "done"),
    ])
    p1 = ProgramGraph({"wait", "done"}, "wait", [
        ("wait", "sync", lambda v: True, lambda v: {**v, "b": 2}, "done"),
    ])

    with pytest.warns(UserWarning, match="Deadlock"):
        ts = compose([p0, p1], {"step": 0, "a": 0, "b": 0}, frozenset({"sync"}))

    # Expected 3-state linear execution:
    # 1. start: (idle, wait), step=0, last=None
    start = (("idle", "wait"), (("a", 0), ("b", 0), ("step", 0)), None)
    # 2. ready: p0 took its internal interleaving edge -> step=1, last=0
    ready = (("ready", "wait"), (("a", 0), ("b", 0), ("step", 1)), 0)
    # 3. done:  p0 and p1 fired "sync" TOGETHER -> both effects (a=1, b=2) applied, last=(0, 1)
    done = (("done", "done"), (("a", 1), ("b", 2), ("step", 1)), (0, 1))

    assert ts.states == {start, ready, done}
    # At `start`, only p0 can move (p1's "sync" is blocked until p0 reaches "ready").
    assert ts.label[start] == {"idle", "wait", "en_0"}
    # At `ready`, both guards for "sync" are satisfied -> BOTH processes are enabled (`en_0`, `en_1`).
    assert ts.label[ready] == {"ready", "wait", "en_0", "en_1", "last_0"}
    # At `done`, both moved synchronously -> BOTH `last_0` and `last_1` appear (plus `deadlock`).
    assert ts.label[done] == {"done", "last_0", "last_1", "deadlock"}


def test_named_edges_interleave_without_sync():
    # Action names like "go" only synchronize when included in the `sync` set.
    # `interleave` uses an empty sync set, so p0 and p1 move completely independently.
    p0 = ProgramGraph({"a", "b"}, "a", [("a", "go", lambda v: True, dict, "b")])
    p1 = ProgramGraph({"x", "y"}, "x", [("x", "go", lambda v: True, dict, "y")])

    with pytest.warns(UserWarning, match="Deadlock"):
        ts = interleave([p0, p1], {})

    # Pure interleaving visits all 2 × 2 = 4 location combinations (not just (a,x) and (b,y)).
    assert {locations for locations, _, _ in ts.states} == {
        ("a", "x"), ("b", "x"), ("a", "y"), ("b", "y")
    }


def test_mutating_action_does_not_corrupt_sibling_edges():
    # Adversarial effect function that mutates its input dict `v` IN PLACE
    # instead of returning a new dict copy.
    def bad_mutator(v):
        v["x"] = 99
        return v

    # Two sibling edges leaving "a" under the same guard `v["x"] == 0`.
    graph = ProgramGraph({"a", "b", "c"}, "a", [
        ("a", lambda v: v["x"] == 0, bad_mutator, "b"),
        ("a", lambda v: v["x"] == 0, lambda v: {**v, "x": 1}, "c"),
    ])

    # Unfolding must isolate each edge with a fresh copy of `v`, so `bad_mutator` on edge 1
    # cannot corrupt `v["x"]` to 99 before edge 2 runs (edge 2 must still see x == 0 -> x := 1).
    with pytest.warns(UserWarning, match="Deadlock"):
        ts = unfold(graph, {"x": 0})
    assert {(s[0][0], dict(s[1])["x"]) for s in ts.states} == {("a", 0), ("b", 99), ("c", 1)}
