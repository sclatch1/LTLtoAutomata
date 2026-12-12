# Person 4 — Dmytro
# Notes for demo:
# - states prints reachable states (with -v labels/edges or --dot graph).
# - check runs LTL -> GNBA -> NBA -> product -> cycle search (or --invariant DFS).
# - Warns to stderr if a formula uses propositions missing from the model.

"""Command-line interface for the LTL model checker."""

import argparse
import runpy
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from . import automata, dot, fairness, ltl, model, search
from .structures import Formula, GNBA, NBA, State, TS


@dataclass
class CheckRun:
    negated: Formula
    gnba: GNBA
    nba: NBA
    product: TS | None
    accepting: set[State]
    product_witness: search.Lasso | None
    model_witness: search.Lasso | None
    tableau: str = "elementary"


def load_model(path: Path) -> tuple[list[model.ProgramGraph], TS]:
    """Load a trusted Python model file into (processes, reachable TS)."""
    data = runpy.run_path(str(path))
    if "TRANSITION_SYSTEM" in data:
        if not isinstance(data["TRANSITION_SYSTEM"], TS):
            raise ValueError(f"{path} TRANSITION_SYSTEM must be a TS instance.")
        return list(data.get("PROCESSES", [])), model.reachable(data["TRANSITION_SYSTEM"])
    if "PROCESSES" not in data:
        raise ValueError(f"{path} must define PROCESSES or TRANSITION_SYSTEM.")
    if not data["PROCESSES"]:
        raise ValueError(f"{path} defines no processes. Fill in PROCESSES first.")
    if "INIT_VARS" not in data:
        raise ValueError(f"{path} must define INIT_VARS.")
    processes = data["PROCESSES"]
    return processes, model.compose(processes, data["INIT_VARS"], data.get("SYNC_ACTIONS", frozenset()))


def load(path: Path) -> tuple[TS, int]:
    """Load a model file and return (ts, process_count)."""
    processes, ts = load_model(path)
    return ts, len(processes)


def run_check(ts: TS, phi: Formula, *, algo: str = "ndfs", tableau: str = "elementary", materialize_product: bool = True) -> CheckRun:
    """Run LTL -> GNBA -> NBA -> product -> emptiness check."""
    negated, letters = ltl.negate(phi), set(ts.label.values())
    if tableau not in ("elementary", "gpvw"):
        raise ValueError(f"Unknown LTL tableau method: {tableau}")
    gnba = ltl.gnba(negated, letters) if tableau == "elementary" else ltl.gpvw(negated, letters)
    nba = automata.degeneralize(gnba)

    product, accepting = (None, set())
    if algo == "on_the_fly":
        witness = automata.on_the_fly_check(ts, nba)
        if materialize_product:
            product, accepting = automata.product(ts, nba)
    else:
        finders = {"ndfs": search.nested_dfs, "tarjan": search.tarjan_emptiness, "shortest": search.shortest_lasso}
        if algo not in finders:
            raise ValueError(f"Unknown search algorithm: {algo}")
        product, accepting = automata.product(ts, nba)
        witness = finders[algo](product, accepting)

    model_witness = ([s for s, _ in witness[0]], [s for s, _ in witness[1]]) if witness else None
    return CheckRun(negated, gnba, nba, product, accepting, witness, model_witness, tableau)


def check(ts: TS, phi: Formula, *, algo: str = "ndfs", tableau: str = "elementary") -> search.Lasso | None:
    """Return a lasso counterexample to phi, or None if phi holds."""
    return run_check(ts, phi, algo=algo, tableau=tableau, materialize_product=False).model_witness


def _edges(ts: TS) -> int:
    return sum(len(t) for t in ts.trans.values())


def _warn_unknown(tree: ltl.Syntax, ts: TS) -> None:
    if unknown := sorted(ltl.syntax_atoms(tree) - ts.ap):
        print(f"[warning] Unknown proposition(s) not in model AP: {', '.join(unknown)}", file=sys.stderr)


def _save_dots(dot_dir: Path, processes: list[model.ProgramGraph], ts: TS, extra: list[tuple[str, Callable[[Path], None]]]) -> None:
    dot_dir.mkdir(parents=True, exist_ok=True)
    steps: list[tuple[str, Callable[[Path], None]]] = []
    if processes:
        steps.append(("00_processes.dot", lambda p: dot.write_processes_dot(processes, p)))
    steps.append(("01_ts.dot", lambda p: dot.write_ts_dot(ts, p)))
    steps.extend(extra)
    print("Stage DOT files:")
    for name, writer in steps:
        writer(dest := dot_dir / name)
        print(f"  {dest}")


def _explain(ts: TS, n_proc: int, formula: str, fair: bool, algo: str, run: CheckRun) -> str:
    dead = sum(1 for lbl in ts.label.values() if "deadlock" in lbl)
    ltl_info = ltl.explain_ltl(run.negated, set(ts.label.values())) if run.tableau == "elementary" else f"Negated basic LTL: {ltl.format_formula(run.negated)}"
    prod = (f"Product: {len(run.product.states)} states, {len(run.product.init)} init, {_edges(run.product)} transitions, {len(run.accepting)} accepting"
            if run.product else "Product: explored on the fly")
    verdict = ("HOLDS (no accepting cycle)." if run.product_witness is None
               else f"VIOLATED (prefix edges: {len(run.product_witness[0]) - 1}, loop edges: {len(run.product_witness[1]) - 1}).")
    return "\n".join([
        "=== 1. Transition System ===",
        f"Processes: {n_proc}, States: {len(ts.states)}, Transitions: {_edges(ts)}, Deadlocks: {dead}",
        f"AP ({len(ts.ap)}): {', '.join(sorted(ts.ap))}",
        "=== 2. LTL -> GNBA ===",
        f"Property: {formula}" + (" (weak fairness)" if fair else "") + f" [{run.tableau}]",
        ltl_info,
        f"GNBA: {len(run.gnba.states)} states, {len(run.gnba.init)} init, {len(run.gnba.accept)} accept set(s)",
        "=== 3. Degeneralized NBA ===",
        f"NBA: {len(run.nba.states)} states, {len(run.nba.accept)} accepting",
        "=== 4. Product (TS x NBA) ===",
        prod,
        f"=== 5. Emptiness Check ({algo}) ===",
        verdict,
    ])


def _run_invariant(args: argparse.Namespace, processes: list[model.ProgramGraph], ts: TS, tree: ltl.Syntax) -> None:
    if args.fair:
        raise ValueError("--invariant checks a state invariant and cannot be combined with --fair")
    prop = tree.children[0] if tree.token == "G" else tree
    _warn_unknown(prop, ts)
    bad_path = search.invariant_path(ts, lambda s: ltl.eval_state_syntax(prop, ts.label[s]))

    if args.explain:
        print("=== 1. Transition System ===")
        print(f"Processes: {len(processes)}, States: {len(ts.states)}, Transitions: {_edges(ts)}")
        print("=== 2. Single-Pass Invariant DFS (chapter 3) ===")
        print("HOLDS" if bad_path is None else f"VIOLATED in {len(bad_path) - 1} step(s)")
        print()

    if bad_path is None:
        print("HOLDS")
    else:
        print("VIOLATED\nPath:\n" + "\n".join(f"  {s}" for s in bad_path))
        if args.dot:
            dot.write_path_dot(bad_path, args.dot)

    if args.dot_dir:
        _save_dots(args.dot_dir, processes, ts, [("02_invariant_path.dot", lambda p: dot.write_path_dot(bad_path, p))] if bad_path else [])


def _print_states(ts: TS, verbose: bool) -> None:
    for idx, s in enumerate(sorted(ts.states, key=search.state_key)):
        if not verbose:
            print(s)
            continue
        print(f"s{idx}{' [init]' if s in ts.init else ''}: {s}")
        print(f"  labels: {', '.join(sorted(ts.label.get(s, frozenset())))}")
        for t in sorted(ts.trans.get(s, ()), key=search.state_key):
            print(f"  -> {t}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m mc")
    commands = parser.add_subparsers(dest="command", required=True)
    st = commands.add_parser("states", help="print reachable states")
    st.add_argument("model", type=Path)
    st.add_argument("-v", "--verbose", action="store_true")
    st.add_argument("--dot", type=Path)

    ck = commands.add_parser("check", help="check an LTL property")
    ck.add_argument("model", type=Path)
    ck.add_argument("formula")
    ck.add_argument("--fair", action="store_true")
    ck.add_argument("--dot", type=Path)
    ck.add_argument("--dot-dir", type=Path)
    ck.add_argument("--explain", action="store_true")
    ck.add_argument("--algo", choices=("ndfs", "tarjan", "shortest", "on_the_fly"), default="ndfs")
    ck.add_argument("--short", action="store_true")
    ck.add_argument("--tableau", choices=("elementary", "gpvw"), default="elementary")
    ck.add_argument("--gpvw", action="store_true")
    ck.add_argument("--invariant", action="store_true")
    args = parser.parse_args()

    try:
        processes, ts = load_model(args.model)
        if args.command == "states":
            _print_states(ts, args.verbose)
            if args.dot:
                dot.write_ts_dot(ts, args.dot)
            return

        tree = ltl.parse(args.formula)
        if args.invariant:
            _run_invariant(args, processes, ts, tree)
            return

        _warn_unknown(tree, ts)
        algo = "shortest" if args.short else args.algo
        tableau = "gpvw" if args.gpvw else args.tableau
        if args.fair:
            tree = fairness.weak_fairness(tree, len(processes))
        run = run_check(ts, ltl.basic(tree), algo=algo, tableau=tableau, materialize_product=bool(args.dot_dir) or algo != "on_the_fly")

        if args.explain:
            print(_explain(ts, len(processes), args.formula, args.fair, algo, run) + "\n")
        if run.model_witness is None:
            print("HOLDS")
        else:
            print("VIOLATED\n" + search.format_lasso(run.model_witness))
            if args.dot:
                dot.write_dot(run.model_witness, args.dot)
        if args.dot_dir:
            extra = [("02_gnba.dot", lambda p: dot.write_gnba_dot(run.gnba, p)),
                     ("03_nba.dot", lambda p: dot.write_nba_dot(run.nba, p)),
                     ("04_product.dot", lambda p: dot.write_product_dot(run.product, run.accepting, run.product_witness, p))]
            if run.model_witness is not None:
                extra.append(("05_counterexample.dot", lambda p: dot.write_dot(run.model_witness, p)))
            _save_dots(args.dot_dir, processes, ts, extra)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
