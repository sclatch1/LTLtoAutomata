# Person 5 — Marina
# What to be ready to explain
# With Victor, trace shared guards, branching and deadlock completion.
# Explain why identical locations can have distinct last-mover labels.

import pytest

from mc.model import ProgramGraph, interleave, reachable, unfold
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
