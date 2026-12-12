# Person 5 — Marina
# What to be ready to explain
# Walk through Exercise 5.20 (p. 307) directly as a 4-state TS with labels a and b.
# Trace the 11-state GNBA for !(G (a -> (!b U (a & b)))) and its counterexample.

"""Baier and Katoen, Exercise 5.20 (p. 307), packaged as a runnable 4-state TS."""

from mc.structures import TS

_LABELS = {
    0: frozenset(),
    1: frozenset({"b"}),
    2: frozenset({"a", "b"}),
    3: frozenset({"a"}),
}

_EDGES = {
    0: {1, 3},
    1: {2},
    2: {3},
    3: {0, 2},
}

TRANSITION_SYSTEM = TS(
    states=set(_LABELS),
    init={0},
    trans=_EDGES,
    label=_LABELS,
    ap=frozenset({"a", "b"}),
)

