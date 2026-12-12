# Person 5 — Marina
# What to be ready to explain
# Explain how Spot independently checks both our NBA translations (via HOA) and model checks.
# Explain why Spot is optional and how to distinguish a skipped test from a pass.

"""Optional independent cross-checks against Spot (automata and model verification)."""

import json
from pathlib import Path

import pytest

from mc import automata, dot, fairness, ltl, search
from mc.__main__ import check, load, load_model
from mc.structures import TS

spot = pytest.importorskip("spot")

MODELS = Path(__file__).resolve().parents[1] / "models"


def _ts_to_spot_hoa(ts: TS) -> str:
    """Encode a Transition System as an all-accepting HOA automaton for Spot intersection."""
    ordered = sorted(ts.states, key=search.state_key)
    ids = {s: i + 1 for i, s in enumerate(ordered)}
    aps = sorted(ts.ap)

    def guard(letter: frozenset[str]) -> str:
        if not aps:
            return "[t]"
        return "[" + "&".join(str(k) if aps[k] in letter else f"!{k}" for k in range(len(aps))) + "]"

    lines = [
        "HOA: v1",
        f"States: {len(ordered) + 1}",
        "Start: 0",
        f"AP: {len(aps)}" + ("" if not aps else " " + " ".join(json.dumps(p) for p in aps)),
        "Acceptance: 0 t",
        "--BODY--",
        "State: 0",
    ]
    for s0 in sorted(ts.init, key=search.state_key):
        lines.append(f"{guard(ts.label[s0])} {ids[s0]}")
    for s in ordered:
        lines.append(f"State: {ids[s]}")
        for t in sorted(ts.trans.get(s, ()), key=search.state_key):
            lines.append(f"{guard(ts.label[t])} {ids[t]}")
    lines.append("--END--")
    return "\n".join(lines) + "\n"


@pytest.mark.parametrize("text", ["G (a <-> X !a)", "F G a", "G F a", "a U !a"])
def test_against_spot_alternating_word(text):
    ts = TS({0, 1}, {0}, {0: {1}, 1: {0}},
            {0: frozenset({"a"}), 1: frozenset()}, frozenset({"a"}))
    word = spot.parse_word("cycle{a; !a}")
    expected = spot.translate(text).intersects(word.as_automaton())
    assert (check(ts, ltl.basic(ltl.parse(text))) is None) == expected


@pytest.mark.parametrize("tableau", ["elementary", "gpvw"])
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
def test_nba_language_equivalence_against_spot(tableau, formula):
    phi = ltl.basic(ltl.parse(formula))
    gnba = ltl.gnba(phi) if tableau == "elementary" else ltl.gpvw(phi)
    nba = automata.degeneralize(gnba)
    ours = spot.automaton(dot.to_hoa(nba))
    theirs = spot.translate(formula, "BA")
    diff = ours.exclusive_word(theirs)
    assert spot.are_equivalent(ours, theirs), f"{tableau} differed on {formula}: {diff}"


@pytest.mark.parametrize("model_name, formula, fair", [
    ("semaphore", "G !(crit0 & crit1)", False),
    ("hyman", "G !(crit0 & crit1)", False),
    ("peterson", "G !(crit0 & crit1)", False),
    ("peterson", "G (wait1 -> F crit1)", False),
    ("peterson", "G (wait1 -> F crit1)", True),
    ("traffic_light", "G (red -> F green)", False),
    ("traffic_light", "G !green", False),
    ("vending_machine", "G (select -> X (soda | beer))", False),
    ("vending_machine", "G (idle -> F beer)", True),
    ("ex5_20", "G (a -> (!b U (a & b)))", False),
    ("ping_pong_handshake", "G (wait <-> busy)", False),
])
def test_model_verification_matches_spot(model_name, formula, fair):
    processes, ts = load_model(MODELS / f"{model_name}.py")
    tree = ltl.parse(formula)
    spot_formula = formula
    if fair:
        tree = fairness.weak_fairness(tree, len(processes))
        spot_formula = ltl.format_formula(ltl.basic(tree))
    phi = ltl.basic(tree)

    ts_aut = spot.automaton(_ts_to_spot_hoa(ts))
    neg_aut = spot.translate(f"!({spot_formula})")
    spot_violated = ts_aut.intersects(neg_aut)

    assert (check(ts, phi, algo="ndfs") is not None) == spot_violated
    assert (check(ts, phi, algo="tarjan") is not None) == spot_violated
    assert (check(ts, phi, algo="on_the_fly") is not None) == spot_violated
    assert (check(ts, phi, algo="ndfs", tableau="gpvw") is not None) == spot_violated
