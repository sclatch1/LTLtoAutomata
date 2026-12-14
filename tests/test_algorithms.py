# Person 5 — Marina
# What to be ready to explain
# Trace the hand-made GNBA and check the acceptance counter with Azzam.
# Explain how the tests catch parser, initial-letter, DFS and loop-output errors.

import pytest

from mc import automata, dot, ltl, search
from mc.__main__ import check
from mc.structures import AP, And, GNBA, Next, TS


def test_precedence():
    assert ltl.basic(ltl.parse("a & X b")) == And(AP("a"), Next(AP("b")))


@pytest.mark.parametrize("text", ["", "(a", "a b", "a U", "a + b"])
def test_invalid_formula(text):
    with pytest.raises(ValueError):
        ltl.parse(text)


def test_two_acceptance_sets():
    empty = frozenset()
    graph = GNBA({0, 1}, {0}, {(0, empty): {1}, (1, empty): {0}},
                 [{0}, {1}], empty)
    nba = automata.degeneralize(graph)
    assert nba.init == {(0, 0)}
    assert nba.accept == {(0, 0)}
    assert nba.trans[(0, 0), empty] == {(1, 1)}
    assert nba.trans[(1, 1), empty] == {(0, 0)}
    assert nba.trans[(1, 0), empty] == {(0, 0)}


def test_initial_letter_and_next():
    labels = {0: frozenset({"extra"}), 1: frozenset({"a"})}
    ts = TS({0, 1}, {0}, {0: {1}, 1: {1}}, labels, frozenset({"a", "extra"}))
    assert check(ts, ltl.basic(ltl.parse("!a & X a"))) is None
    assert check(ts, AP("a")) is not None


def test_search_and_dot(tmp_path):
    edges = {0: {1}, 1: {2}, 2: {1}, 3: {3}}
    ts = TS(set(edges), {0}, edges, {s: frozenset() for s in edges}, frozenset())
    assert search.invariant(ts, lambda s: s != 3)
    assert search.invariant_path(ts, lambda s: s != 2) == [0, 1, 2]
    assert search.nested_dfs(ts, {0, 3}) is None
    witness = search.nested_dfs(ts, {1})
    assert witness == ([0, 1], [1, 2, 1])
    output = tmp_path / "loop.dot"
    dot.write_dot(witness, output)
    assert "n2 -> n1" in output.read_text()


def test_tarjan_reachable_components():
    edges = {0: {1}, 1: {2}, 2: {1, 3}, 3: {3}, 4: {4}, 5: set()}
    ts = TS(set(edges), {0, 5}, edges, {s: frozenset() for s in edges}, frozenset())
    groups = list(search.components(ts, {}))
    assert len(groups) == 4
    assert {frozenset(g) for g in groups} == set(map(frozenset, [{0}, {1, 2}, {3}, {5}]))
    assert search.tarjan(ts, {0, 4, 5}) is None
    assert search.tarjan(ts, {2}) == ([0, 1, 2], [2, 1, 2])
    assert search.tarjan(ts, {3}) == ([0, 1, 2, 3], [3, 3])
