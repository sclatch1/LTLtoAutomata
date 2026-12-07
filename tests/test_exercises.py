# Person 5 — Marina
# What to be ready to explain
# Reproduce the hand-solved counts with David and trace the example words.
# Explain how a finite graph represents a repeating word and why checking
# selected examples alone cannot establish language equivalence.

import pytest

from mc import automata, ltl, search
from mc.__main__ import check
from mc.structures import TS

ALTERNATE = "G (a <-> X !a)"
UNTIL = "(a & X a) U !a"


@pytest.mark.parametrize("text, size", [(ALTERNATE, 6), (UNTIL, 5)])
def test_elementary_sets(text, size):
    phi = ltl.basic(ltl.parse(text))
    assert len(ltl.elementary(ltl.closure(phi))) == size


def test_517_initial_sets():
    phi = ltl.basic(ltl.parse(ALTERNATE))
    graph = ltl.gnba(phi)
    assert len(graph.init) == 2
    assert graph.init == {state for state in graph.states if phi in state}


@pytest.mark.parametrize("text, bits, repeat_from, accepted", [
    (ALTERNATE, "10", 0, True),
    (ALTERNATE, "01", 0, True),
    (ALTERNATE, "00", 0, False),
    (ALTERNATE, "11", 0, False),
    (ALTERNATE, "001", 1, False),
    (UNTIL, "0", 0, True),
    (UNTIL, "01", 1, True),
    (UNTIL, "1", 0, False),
    (UNTIL, "10", 1, False),
])
def test_example_word(text, bits, repeat_from, accepted):
    # Each position is a state. The final edge returns to repeat_from.
    states = set(range(len(bits)))
    edges = {i: {i + 1} for i in states}
    edges[len(bits) - 1] = {repeat_from}
    labels = {i: frozenset({"a"} if bits[i] == "1" else set()) for i in states}
    ts = TS(states, {0}, edges, labels, frozenset({"a"}))
    phi = ltl.basic(ltl.parse(text))
    nba = automata.degeneralize(ltl.gnba(phi))
    product, accepting = automata.product(ts, nba)
    assert (search.nested_dfs(product, accepting) is not None) == accepted


def test_520():
    # Baier & Katoen, Exercise 5.20, p. 307. Number states as in the diagram.
    labels = {0: frozenset(), 1: frozenset("b"),
              2: frozenset("ab"), 3: frozenset("a")}
    edges = {0: {1, 3}, 1: {2}, 2: {3}, 3: {0, 2}}
    ts = TS(set(labels), {0}, edges, labels, frozenset("ab"))
    phi = ltl.basic(ltl.parse("G (a -> (!b U (a & b)))"))
    assert len(ltl.elementary(ltl.closure(ltl.negate(phi)))) == 11
    assert check(ts, phi) is not None
