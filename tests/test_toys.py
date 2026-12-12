# Person 5 — Marina
# What to be ready to explain
# Walk through each non-mutex toy model's exact state count and expected verdicts.
# Explain why vending_machine violates G (idle -> F beer) even under --fair.

"""Tests for standalone toy models beyond mutex/scheduler fairness."""

import subprocess
import sys
from pathlib import Path

import pytest

from mc import fairness, ltl, model
from mc.__main__ import check, load, load_model

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "models"


def _verdict(ts, formula: str, *, fair: bool = False, count: int = 1, algo: str = "shortest") -> bool:
    tree = ltl.parse(formula)
    if fair:
        tree = fairness.weak_fairness(tree, count)
    return check(ts, ltl.basic(tree), algo=algo) is None


def test_traffic_light():
    ts, count = load(MODELS / "traffic_light.py")
    assert count == 1
    assert len(ts.states) == 4  # red(init), green, yellow, red(last=0)
    assert all("deadlock" not in lbl for lbl in ts.label.values())

    assert _verdict(ts, "G (red -> F green)") is True
    assert _verdict(ts, "G (green -> X yellow)") is True
    assert _verdict(ts, "G !(green & red)") is True

    witness = check(ts, ltl.basic(ltl.parse("G !green")), algo="shortest")
    assert witness is not None
    prefix, loop = witness
    assert [s[0][0] for s in prefix] == ["red", "green", "yellow", "red"]
    assert [s[0][0] for s in loop] == ["red", "green", "yellow", "red"]


def test_vending_machine():
    ts, count = load(MODELS / "vending_machine.py")
    assert count == 1
    assert len(ts.states) == 6
    assert all("deadlock" not in lbl for lbl in ts.label.values())

    assert _verdict(ts, "G (select -> X (soda | beer))") is True
    assert _verdict(ts, "G (paid -> F select)") is True
    assert _verdict(ts, "G !deadlock") is True

    # Nondeterministic choice of soda forever violates beer liveness even with --fair.
    assert _verdict(ts, "G (idle -> F beer)", fair=False, count=count) is False
    assert _verdict(ts, "G (idle -> F beer)", fair=True, count=count) is False


def test_deadlock_demo():
    with pytest.warns(UserWarning, match="Deadlock"):
        ts, count = load(MODELS / "deadlock_demo.py")
    assert count == 1
    assert len(ts.states) == 4
    dead_states = [s for s, lbl in ts.label.items() if "deadlock" in lbl]
    assert len(dead_states) == 1
    assert dead_states[0][0] == ("done",)
    assert ts.trans[dead_states[0]] == {dead_states[0]}

    assert _verdict(ts, "G !deadlock") is False
    assert _verdict(ts, "F deadlock") is False
    assert _verdict(ts, "G (done -> deadlock)") is True

    witness = check(ts, ltl.basic(ltl.parse("G !deadlock")), algo="shortest")
    assert witness is not None
    prefix, loop = witness
    assert [s[0][0] for s in prefix] == ["start", "step1", "done"]
    assert [s[0][0] for s in loop] == ["done", "done"]


def test_ex5_20_model_and_cli(tmp_path):
    processes, ts = load_model(MODELS / "ex5_20.py")
    assert processes == []
    assert len(ts.states) == 4

    phi = ltl.basic(ltl.parse("G (a -> (!b U (a & b)))"))
    assert len(ltl.elementary(ltl.closure(ltl.negate(phi)))) == 11
    assert check(ts, phi, algo="shortest") is not None

    stages = tmp_path / "ex5_20_stages"
    res = subprocess.run(
        [
            sys.executable, "-m", "mc", "check",
            str(MODELS / "ex5_20.py"), "G (a -> (!b U (a & b)))",
            "--short", "--explain", "--dot-dir", str(stages),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "VIOLATED" in res.stdout
    assert "GNBA: 11 states" in res.stdout
    assert not (stages / "00_processes.dot").exists()
    for name in ("01_ts.dot", "02_gnba.dot", "03_nba.dot", "04_product.dot", "05_counterexample.dot"):
        assert (stages / name).exists()


def test_ping_pong_handshake_model():
    processes, ts = load_model(MODELS / "ping_pong_handshake.py")
    assert len(processes) == 2
    assert len(ts.states) == 4
    assert all("deadlock" not in lbl for lbl in ts.label.values())

    assert _verdict(ts, "G (wait <-> busy)") is True
    assert _verdict(ts, "G (req -> F idle)") is True
    assert _verdict(ts, "G !deadlock") is True

    # Without handshaking, Client and Server desynchronize and violate wait <-> busy.
    async_ts = model.interleave(processes, {})
    assert len(async_ts.states) > 4
    assert _verdict(async_ts, "G (wait <-> busy)") is False
