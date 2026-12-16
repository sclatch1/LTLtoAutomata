# Person 5 — Marina
# What to be ready to explain
# Justify each expected verdict and explain the two semaphore counts.
# Demonstrate why Peterson progress depends on fairness.

import runpy
from pathlib import Path

import pytest

from mc import fairness, ltl, model
from mc.__main__ import check, load

MODELS = Path(__file__).resolve().parents[1] / "models"
MUTEX = "G !(crit0 & crit1)"
PROGRESS = "G (wait1 -> F crit1)"


def test_semaphore_size():
    ts, _ = load(MODELS / "semaphore.py")
    # Figure 3.6 counts locations and semaphore values. Our fairness labels
    # distinguish histories with different last movers at the same configuration.
    configurations = {(locations, values) for locations, values, last in ts.states}
    assert len(configurations) == 8
    assert len(ts.states) == 15


@pytest.mark.parametrize("name, text, fair, holds", [
    ("semaphore", MUTEX, False, True),
    ("hyman", MUTEX, False, False),
    ("peterson", MUTEX, False, True),
    ("peterson", PROGRESS, False, False),
    ("peterson", PROGRESS, True, True),
])
def test_property(name, text, fair, holds):
    ts, count = load(MODELS / f"{name}.py")
    tree = ltl.parse(text)
    if fair:
        tree = fairness.weak_fairness(tree, count)
    assert (check(ts, ltl.basic(tree)) is None) == holds


def holds(ts, text: str) -> bool:
    return check(ts, ltl.basic(ltl.parse(text))) is None


def test_traffic_light():
    ts, count = load(MODELS / "traffic_light.py")
    assert count == 1
    # red at the start (no last mover) and red after yellow (last mover 0).
    assert len(ts.states) == 4
    assert all("deadlock" not in label for label in ts.label.values())
    assert holds(ts, "G (red -> F green)")
    assert holds(ts, "G (green -> X yellow)")
    assert holds(ts, "G !(green & red)")
    assert not holds(ts, "G !green")


def test_ping_pong_handshake():
    ts, count = load(MODELS / "ping_pong_handshake.py")
    assert count == 2
    # (idle, ready), (req, ready), (wait, busy), and (idle, ready) after send_ack.
    assert len(ts.states) == 4
    assert all("deadlock" not in label for label in ts.label.values())
    assert holds(ts, "G (wait <-> busy)")
    assert holds(ts, "G (req -> F idle)")
    assert holds(ts, "G !deadlock")


def test_ping_pong_without_handshake():
    # The same processes, interleaved: Client and Server get out of step.
    processes = runpy.run_path(str(MODELS / "ping_pong_handshake.py"))["PROCESSES"]
    ts = model.interleave(processes, {})
    assert len(ts.states) > 4
    assert not holds(ts, "G (wait <-> busy)")
