# Person 5 — Marina
# What to be ready to explain
# Explain how Spot independently checks the same formula on a repeating word.
# Explain why Spot is optional and how to distinguish a skipped test from a pass.

"""Optional independent checks on the infinite word alternating a and !a."""

import pytest

from mc import ltl
from mc.__main__ import check
from mc.structures import TS

spot = pytest.importorskip("spot")


@pytest.mark.parametrize("text", ["G (a <-> X !a)", "F G a", "G F a", "a U !a"])
def test_against_spot(text):
    ts = TS({0, 1}, {0}, {0: {1}, 1: {0}},
            {0: frozenset({"a"}), 1: frozenset()}, frozenset({"a"}))
    word = spot.parse_word("cycle{a; !a}")
    expected = spot.translate(text).intersects(word.as_automaton())
    assert (check(ts, ltl.basic(ltl.parse(text))) is None) == expected
