"""Tests for multi-stage formatting, DOT exports, shortest lassos and CLI flags."""

import subprocess
import sys
from pathlib import Path

import pytest

from mc import automata, dot, ltl, model, search
from mc.__main__ import check, load_model
from mc.structures import AP, And, GNBA, NBA, Next, Not, TS, TrueF, Until

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "models"


def _assert_valid_dot(text: str, expected_header: str = "digraph ") -> None:
    stripped = text.strip()
    assert stripped.startswith(expected_header)
    assert stripped.endswith("}")
    assert stripped.count("{") == stripped.count("}")
    for line in stripped.splitlines()[1:-1]:
        s = line.strip()
        if s:
            assert s.endswith(";") or s.endswith("{") or s == "}"


def test_formatting_helpers():
    assert ltl.format_formula(TrueF()) == "true"
    assert ltl.format_formula(Not(TrueF())) == "false"
    assert ltl.format_formula(AP("a")) == "a"
    assert ltl.format_formula(Not(AP("a"))) == "!a"
    assert ltl.format_formula(And(AP("a"), Next(AP("b")))) == "(a & X b)"
    assert ltl.format_formula(Not(Until(TrueF(), AP("crit")))) == "!(true U crit)"

    raw_state = (("idle0", "wait1"), (("flag0", 0), ("flag1", 1), ("turn", 0)), 1)
    formatted = dot.format_model_state(raw_state)
    assert formatted == "idle0, wait1\nflag0=0 flag1=1 turn=0\nlast=1"
    init_state = (("idle0",), (), None)
    assert dot.format_model_state(init_state) == "idle0\ninit"
    assert dot.format_model_state(42) == "42"

    assert dot.format_letter(frozenset()) == "∅"
    assert dot.format_letter(frozenset({"b", "a"})) == "{a, b}"


def test_explain_ltl_small_and_zero_until():
    phi = ltl.basic(ltl.parse("G (a <-> X !a)"))
    explanation = ltl.explain_ltl(phi)
    assert "Basic LTL:" in explanation
    assert "Closure (14):" in explanation
    assert "Elementary sets (6):" in explanation
    assert "Acceptance sets (1):" in explanation
    assert "q0" in explanation and "q5" in explanation

    trivial = ltl.explain_ltl(TrueF())
    assert "(none: all states accept)" in trivial


def test_program_graph_and_processes_dot(tmp_path):
    g0 = model.ProgramGraph({"idle", "crit"}, "idle", [
        ("idle", lambda v: True, dict, "crit"),
        ("crit", lambda v: True, dict, "idle"),
    ])
    single = tmp_path / "pg.dot"
    dot.write_program_graph_dot(g0, single, title="sem0", edge_labels=["enter", "exit"])
    single_text = single.read_text(encoding="utf-8")
    _assert_valid_dot(single_text, "digraph sem0 {")
    assert '"enter"' in single_text
    assert '"exit"' in single_text

    processes, _ = load_model(MODELS / "semaphore.py")
    multi = tmp_path / "procs.dot"
    dot.write_processes_dot(processes, multi)
    multi_text = multi.read_text(encoding="utf-8")
    _assert_valid_dot(multi_text, "digraph processes {")
    assert "subgraph cluster_0" in multi_text
    assert "subgraph cluster_1" in multi_text


def test_ts_gnba_nba_and_product_dot(tmp_path):
    graph = model.ProgramGraph({"start", "dead"}, "start", [
        ("start", lambda v: True, dict, "dead"),
    ])
    with pytest.warns(UserWarning, match="Deadlock"):
        ts = model.unfold(graph, {"x": 1})
    ts_dot = tmp_path / "ts.dot"
    dot.write_ts_dot(ts, ts_dot)
    ts_text = ts_dot.read_text(encoding="utf-8")
    _assert_valid_dot(ts_text)
    assert "deadlock" in ts_text
    assert "color=red" in ts_text
    assert "__init_s" in ts_text

    ts_compact = tmp_path / "ts_compact.dot"
    dot.write_ts_dot(ts, ts_compact, show_fairness_labels=False)
    assert "en_0" not in ts_compact.read_text(encoding="utf-8")

    phi = ltl.basic(ltl.parse("!(true U dead)"))
    gnba = ltl.gnba(ltl.negate(phi), set(ts.label.values()))
    gnba_dot = tmp_path / "gnba.dot"
    dot.write_gnba_dot(gnba, gnba_dot)
    gnba_text = gnba_dot.read_text(encoding="utf-8")
    _assert_valid_dot(gnba_text)
    assert "[F0]" in gnba_text
    assert "peripheries=2" in gnba_text

    nba = automata.degeneralize(gnba)
    nba_dot = tmp_path / "nba.dot"
    dot.write_nba_dot(nba, nba_dot)
    nba_text = nba_dot.read_text(encoding="utf-8")
    _assert_valid_dot(nba_text)
    assert "shape=doublecircle" in nba_text

    # Also check hand-made non-elementary NBA rendering
    handmade = NBA({0, 1}, {0}, {(0, frozenset()): {1}, (1, frozenset()): {1}}, {1}, frozenset())
    handmade_dot = tmp_path / "handmade.dot"
    dot.write_nba_dot(handmade, handmade_dot)
    _assert_valid_dot(handmade_dot.read_text(encoding="utf-8"))

    # Also check hand-made GNBA rendering
    handmade_g = GNBA({0, 1}, {0}, {(0, frozenset()): {1}}, [{1}], frozenset())
    handmade_g_dot = tmp_path / "handmade_g.dot"
    dot.write_gnba_dot(handmade_g, handmade_g_dot)
    _assert_valid_dot(handmade_g_dot.read_text(encoding="utf-8"))

    product, accepting = automata.product(ts, nba)
    witness = search.shortest_lasso(product, accepting)
    assert witness is not None
    prod_dot = tmp_path / "product.dot"
    dot.write_product_dot(product, accepting, witness, prod_dot)
    prod_text = prod_dot.read_text(encoding="utf-8")
    _assert_valid_dot(prod_text)
    assert "shape=doublecircle" in prod_text
    assert "color=blue, penwidth=2.5" in prod_text

    prod_no_witness = tmp_path / "product_plain.dot"
    dot.write_product_dot(product, accepting, None, prod_no_witness)
    _assert_valid_dot(prod_no_witness.read_text(encoding="utf-8"))


def test_shortest_lasso_picks_minimal_and_matches_verdicts():
    # Two cycles from 0: 0 -> 1 -> 2 -> 3 -> 1 (4 edges) vs 0 -> 4 -> 4 (2 edges)
    edges = {0: {1, 4}, 1: {2}, 2: {3}, 3: {1}, 4: {4}}
    ts = TS(set(edges), {0}, edges, {s: frozenset() for s in edges}, frozenset())
    assert search.shortest_lasso(ts, {1, 4}) == ([0, 4], [4, 4])
    assert search.shortest_lasso(ts, {0}) is None

    # Hyman shortest counterexample must be compact and reach (crit0, crit1)
    _, hyman_ts = load_model(MODELS / "hyman.py")
    hyman_witness = check(hyman_ts, ltl.basic(ltl.parse("G !(crit0 & crit1)")), algo="shortest")
    assert hyman_witness is not None
    prefix, loop = hyman_witness
    assert (len(prefix) - 1) + (len(loop) - 1) <= 10
    assert any("crit0" in s[0] and "crit1" in s[0] for s in prefix + loop)

    # Peterson progress without fairness: short lasso; with fairness: HOLDS
    from mc import fairness
    _, peterson_ts = load_model(MODELS / "peterson.py")
    prog = ltl.parse("G (wait1 -> F crit1)")
    assert check(peterson_ts, ltl.basic(prog), algo="shortest") is not None
    fair_prog = fairness.weak_fairness(prog, 2)
    assert check(peterson_ts, ltl.basic(fair_prog), algo="shortest") is None


def test_cli_states_explain_and_dot_dir(tmp_path):
    sem_dot = tmp_path / "sem.dot"
    res_states = subprocess.run(
        [sys.executable, "-m", "mc", "states", str(MODELS / "semaphore.py"), "--verbose", "--dot", str(sem_dot)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "labels:" in res_states.stdout
    _assert_valid_dot(sem_dot.read_text(encoding="utf-8"))

    stages_dir = tmp_path / "hyman_stages"
    ce_dot = tmp_path / "hyman_ce.dot"
    res_check = subprocess.run(
        [
            sys.executable, "-m", "mc", "check",
            str(MODELS / "hyman.py"), "G !(crit0 & crit1)",
            "--short", "--explain", "--dot", str(ce_dot), "--dot-dir", str(stages_dir),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "=== 1. Transition System ===" in res_check.stdout
    assert "=== 5. Emptiness Check (shortest) ===" in res_check.stdout
    assert "VIOLATED" in res_check.stdout
    _assert_valid_dot(ce_dot.read_text(encoding="utf-8"))
    for name in (
        "00_processes.dot",
        "01_ts.dot",
        "02_gnba.dot",
        "03_nba.dot",
        "04_product.dot",
        "05_counterexample.dot",
    ):
        _assert_valid_dot((stages_dir / name).read_text(encoding="utf-8"))

    holds_dir = tmp_path / "sem_stages"
    res_holds = subprocess.run(
        [
            sys.executable, "-m", "mc", "check",
            str(MODELS / "semaphore.py"), "G !(crit0 & crit1)",
            "--dot-dir", str(holds_dir),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "HOLDS" in res_holds.stdout
    assert (holds_dir / "04_product.dot").exists()
    assert not (holds_dir / "05_counterexample.dot").exists()


def test_cli_unknown_ap_warning_invariant_and_determinism(tmp_path):
    import os

    warn_res = subprocess.run(
        [sys.executable, "-m", "mc", "check", str(MODELS / "semaphore.py"), "G !(crit0 & crit2)"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "Unknown proposition(s) not in model AP: crit2" in warn_res.stderr
    assert "HOLDS" in warn_res.stdout

    inv_holds = subprocess.run(
        [sys.executable, "-m", "mc", "check", str(MODELS / "semaphore.py"), "!(crit0 & crit1)", "--invariant", "--explain"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "Single-Pass Invariant DFS" in inv_holds.stdout
    assert "HOLDS" in inv_holds.stdout

    inv_dot = tmp_path / "inv_path.dot"
    inv_dir = tmp_path / "inv_stages"
    inv_viol = subprocess.run(
        [sys.executable, "-m", "mc", "check", str(MODELS / "hyman.py"), "G !(crit0 & crit1)", "--invariant", "--dot", str(inv_dot), "--dot-dir", str(inv_dir)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "VIOLATED" in inv_viol.stdout
    assert "Path:" in inv_viol.stdout
    assert "Stage DOT files:" in inv_viol.stdout
    _assert_valid_dot(inv_dot.read_text(encoding="utf-8"), "digraph invariant_counterexample {")
    _assert_valid_dot((inv_dir / "02_invariant_path.dot").read_text(encoding="utf-8"), "digraph invariant_counterexample {")

    inv_bad = subprocess.run(
        [sys.executable, "-m", "mc", "check", str(MODELS / "semaphore.py"), "F crit0", "--invariant"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert inv_bad.returncode != 0

    # Reproducibility across different PYTHONHASHSEED values
    outputs_states = []
    outputs_hyman = []
    for seed in ("1", "42"):
        env = {**os.environ, "PYTHONHASHSEED": seed}
        outputs_states.append(subprocess.run(
            [sys.executable, "-m", "mc", "states", str(MODELS / "semaphore.py")],
            cwd=ROOT, env=env, capture_output=True, text=True, check=True,
        ).stdout)
        outputs_hyman.append(subprocess.run(
            [sys.executable, "-m", "mc", "check", str(MODELS / "hyman.py"), "G !(crit0 & crit1)", "--short"],
            cwd=ROOT, env=env, capture_output=True, text=True, check=True,
        ).stdout)
    assert outputs_states[0] == outputs_states[1]
    assert outputs_hyman[0] == outputs_hyman[1]
