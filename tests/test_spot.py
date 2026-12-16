# Person 5 — Marina
# What to be ready to explain
# Explain how Spot independently checks the same formula on a repeating word.
# Explain how Spot checks that our NBA accepts exactly the words of phi (via HOA).
# Explain how Spot checks our verdicts on the real models.
# Explain why Spot is optional and how to distinguish a skipped test from a pass.

"""Optional independent checks against Spot: one word, automaton languages, model verdicts."""

import json
from pathlib import Path

import pytest

from mc import automata, dot, fairness, ltl
from mc.__main__ import check, load
from mc.structures import TS

spot = pytest.importorskip("spot")

MODELS = Path(__file__).resolve().parents[1] / "models"


@pytest.mark.parametrize("text", ["G (a <-> X !a)", "F G a", "G F a", "a U !a"])
def test_against_spot(text):
    ts = TS({0, 1}, {0}, {0: {1}, 1: {0}},
            {0: frozenset({"a"}), 1: frozenset()}, frozenset({"a"}))
    word = spot.parse_word("cycle{a; !a}")
    expected = spot.translate(text).intersects(word.as_automaton())
    assert (check(ts, ltl.basic(ltl.parse(text))) is None) == expected


@pytest.mark.parametrize("formula", [
    "a U b",
    "G F a",
    "F G a",
    "G (a -> F b)",
    "G (a <-> X !a)",
    "(a & X a) U !a",
    "G (a -> (!b U (a & b)))",
    "a U (b U c)",
    "!(a & X b)",
    "X (a | !b)",
    "true",
    "false",
])
def test_nba_language_equivalence_against_spot(formula):
    # Spec: our NBA for phi accepts exactly Words(phi). Spot builds its own
    # automaton and checks inclusion in both directions.
    nba = automata.degeneralize(ltl.gnba(ltl.basic(ltl.parse(formula))))
    ours = spot.automaton(dot.to_hoa(nba))
    theirs = spot.translate(formula, "BA")
    # If they differ, Spot gives a word that only one of them accepts.
    difference = ours.exclusive_word(theirs)
    assert spot.are_equivalent(ours, theirs), f"differ on {formula}: {difference}"


def ts_to_hoa(ts: TS) -> str:
    """The TS as an automaton whose language is exactly Traces(TS) (all states accept)."""
    states = sorted(ts.states, key=repr)
    ids = {s: i + 1 for i, s in enumerate(states)}  # state 0 is a fresh start state
    aps = sorted(ts.ap)
    lines = [
        "HOA: v1",
        f"States: {len(states) + 1}",
        "Start: 0",
        f"AP: {len(aps)}" + "".join(" " + json.dumps(p) for p in aps),
        "Acceptance: 0 t",
        "--BODY--",
        "State: 0",
    ]
    # As in our product: reading L(s) moves the automaton into state s.
    lines += [f"{dot.guard(ts.label[s], aps)} {ids[s]}" for s in sorted(ts.init, key=repr)]
    for s in states:
        lines.append(f"State: {ids[s]}")
        lines += [f"{dot.guard(ts.label[t], aps)} {ids[t]}" for t in sorted(ts.trans[s], key=repr)]
    lines.append("--END--")
    return "\n".join(lines) + "\n"


@pytest.mark.parametrize("name, formula, fair", [
    ("semaphore", "G !(crit0 & crit1)", False),
    ("semaphore", "F crit0", False),
    ("semaphore", "F crit0", True),
    ("hyman", "G !(crit0 & crit1)", False),
    ("peterson", "G !(crit0 & crit1)", False),
    ("peterson", "G (wait1 -> F crit1)", False),
    ("peterson", "G (wait1 -> F crit1)", True),
    ("traffic_light", "G (red -> F green)", False),
    ("traffic_light", "G !green", False),
    ("ping_pong_handshake", "G (wait <-> busy)", False),
    ("ping_pong_handshake", "G (req -> F idle)", True),
])
def test_model_verification_matches_spot(name, formula, fair):
    # Spec: TS satisfies phi iff Traces(TS) and Words(!phi) share no word.
    ts, count = load(MODELS / f"{name}.py")
    tree = ltl.parse(formula)
    spot_formula = formula
    if fair:
        tree = fairness.weak_fairness(tree, count)
        # Spot gets the fairness assumption as its own text, not from our parser.
        fair_text = " & ".join(f"G F (!en_{i} | last_{i})" for i in range(count))
        spot_formula = f"({fair_text}) -> ({formula})"
    phi = ltl.basic(tree)

    traces = spot.automaton(ts_to_hoa(ts))
    violated = traces.intersects(spot.translate(f"!({spot_formula})"))

    assert (check(ts, phi) is not None) == violated
    assert (check(ts, phi, tarjan=True) is not None) == violated
