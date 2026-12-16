# Person 5 — Marina
# What to be ready to explain
# With Victor, trace shared guards, branching and deadlock completion.
# Explain why identical locations can have distinct last-mover labels.

import pytest

from mc.model import ProgramGraph, compose, handshake, interleave, reachable, unfold
from mc.structures import TS


def test_unfold_branches_and_deadlocks():
    graph = ProgramGraph({"a", "b", "unused"}, "a", [
        ("a", lambda v: True, lambda v: {**v, "x": 1}, "b"),
        ("a", lambda v: True, lambda v: {**v, "x": 2}, "b"),
    ])
    initial = {"z": 3, "x": 0}
    with pytest.warns(UserWarning, match="Deadlock") as warnings:
        ts = unfold(graph, initial)
    assert len(warnings) == 2
    start = (("a",), (("x", 0), ("z", 3)), None)
    assert ts.init == {start}
    assert ts.label[start] == {"a", "en_0"}
    ends = {(("b",), (("x", x), ("z", 3)), 0) for x in (1, 2)}
    assert ts.states == ends | {start}
    assert ts.trans[start] == ends
    for end in ends:
        assert ts.trans[end] == {end}
        assert ts.label[end] == {"b", "last_0", "deadlock"}
    assert initial == {"z": 3, "x": 0}


def test_shared_guard_changes_after_other_process_moves():
    first = ProgramGraph({"a"}, "a", [
        ("a", lambda v: v["turn"] == 0, lambda v: {"turn": 1}, "a"),
    ])
    second = ProgramGraph({"b"}, "b", [
        ("b", lambda v: v["turn"] == 1, lambda v: {"turn": 0}, "b"),
    ])
    ts = interleave([first, second], {"turn": 0})
    start, = ts.init
    after_first, = ts.trans[start]
    after_second, = ts.trans[after_first]
    assert ts.trans[after_second] == {after_first}
    assert ts.label[start] == {"a", "b", "en_0"}
    assert ts.label[after_first] == {"a", "b", "en_1", "last_0"}
    assert ts.label[after_second] == {"a", "b", "en_0", "last_1"}
    assert all(letter <= ts.ap for letter in ts.label.values())


def test_both_enabled_moves_keep_distinct_histories():
    graph = ProgramGraph({"a"}, "a", [("a", lambda v: True, dict, "a")])
    ts = interleave([graph, graph], {})
    start, = ts.init
    assert ts.label[start] == {"a", "en_0", "en_1"}
    assert ts.trans[start] == {(("a", "a"), (), i) for i in (0, 1)}
    assert len(ts.states) == 3


def test_reachable_from_all_initial_states():
    states = {0, 1, 2, 3}
    ts = TS(states, {0, 2}, {0: {1}, 1: {0}, 3: {3}},
            {s: frozenset() for s in states}, frozenset())
    result = reachable(ts)
    assert result.states == result.label.keys() == {0, 1, 2}
    assert result.trans == {0: {1}, 1: {0}, 2: set()}
    assert result.init == {0, 2}
    assert 3 in ts.states


def test_invalid_locations():
    with pytest.raises(ValueError, match="initial"):
        ProgramGraph({"a"}, "b", [])
    with pytest.raises(ValueError, match="edge"):
        ProgramGraph({"a"}, "a", [("a", lambda v: True, dict, "b")])
    with pytest.raises(ValueError, match="4 or 5"):
        ProgramGraph({"a"}, "a", [("a", lambda v: True, "a")])  # type: ignore[list-item]


def test_handshake_blocks_when_partner_not_ready():
    # Both processes have "go", but only p0 is at the source of its go-edge.
    p0 = ProgramGraph({"a", "b"}, "a", [("a", "go", lambda v: True, dict, "b")])
    p1 = ProgramGraph({"x", "y"}, "x", [("y", "go", lambda v: True, dict, "x")])
    with pytest.warns(UserWarning, match="Deadlock"):
        ts = handshake([p0, p1], {}, {"go"})
    start, = ts.init
    assert len(ts.states) == 1
    assert ts.trans[start] == {start}
    assert ts.label[start] == {"a", "x", "deadlock"}


def test_handshake_synchronizes_and_mixes_with_interleaving():
    p0 = ProgramGraph({"idle", "ready", "done"}, "idle", [
        ("idle", None, lambda v: True, lambda v: {**v, "step": v["step"] + 1}, "ready"),
        ("ready", "sync", lambda v: v["step"] >= 1, lambda v: {**v, "a": 1}, "done"),
    ])
    p1 = ProgramGraph({"wait", "done"}, "wait", [
        ("wait", "sync", lambda v: True, lambda v: {**v, "b": 2}, "done"),
    ])
    with pytest.warns(UserWarning, match="Deadlock"):
        ts = compose([p0, p1], {"step": 0, "a": 0, "b": 0}, frozenset({"sync"}))

    start = (("idle", "wait"), (("a", 0), ("b", 0), ("step", 0)), None)
    ready = (("ready", "wait"), (("a", 0), ("b", 0), ("step", 1)), 0)
    done = (("done", "done"), (("a", 1), ("b", 2), ("step", 1)), (0, 1))
    assert ts.states == {start, ready, done}
    assert ts.label[start] == {"idle", "wait", "en_0"}
    assert ts.label[ready] == {"ready", "wait", "en_0", "en_1", "last_0"}
    assert ts.label[done] == {"done", "last_0", "last_1", "deadlock"}


def test_named_edges_interleave_without_sync():
    # Without a sync set, an action name changes nothing: each edge moves alone.
    p0 = ProgramGraph({"a", "b"}, "a", [("a", "go", lambda v: True, dict, "b")])
    p1 = ProgramGraph({"x", "y"}, "x", [("x", "go", lambda v: True, dict, "y")])
    with pytest.warns(UserWarning, match="Deadlock"):
        ts = interleave([p0, p1], {})
    assert {locations for locations, _, _ in ts.states} == {
        ("a", "x"), ("b", "x"), ("a", "y"), ("b", "y")
    }


def test_mutating_action_does_not_corrupt_sibling_edges():
    def bad_mutator(v):
        v["x"] = 99
        return v

    graph = ProgramGraph({"a", "b", "c"}, "a", [
        ("a", lambda v: v["x"] == 0, bad_mutator, "b"),
        ("a", lambda v: v["x"] == 0, lambda v: {**v, "x": 1}, "c"),
    ])
    with pytest.warns(UserWarning, match="Deadlock"):
        ts = unfold(graph, {"x": 0})
    assert {(s[0][0], dict(s[1])["x"]) for s in ts.states} == {("a", 0), ("b", 99), ("c", 1)}
