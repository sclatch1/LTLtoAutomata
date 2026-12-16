# Person 4 — Dmytro
# What to be ready to explain
# Walk through both commands and identify each module in the pipeline.
# Explain why we negate the property after adding any fairness assumption.
# Connect an accepting product cycle to VIOLATED and its absence to HOLDS.
# Show how the witness becomes a model trace and when DOT output is written.

"""Command-line entry point."""

import argparse
import runpy
from pathlib import Path

from . import automata, dot, fairness, ltl, model, search
from .structures import Formula, TS


def load(path: Path) -> tuple[TS, int]:
    """Load a trusted model and request its reachable transition system."""
    data = runpy.run_path(str(path))
    processes = data["PROCESSES"]
    if not processes:
        raise ValueError(f"{path} defines no processes. Fill in PROCESSES first.")
    # Optional: action names that processes must take together (handshaking).
    sync = frozenset(data.get("SYNC_ACTIONS", ()))
    ts = model.compose(processes, data["INIT_VARS"], sync)
    return ts, len(processes)


def check(ts: TS, phi: Formula, *, tarjan: bool = False) -> search.Lasso | None:
    """Request a counterexample to phi using the Büchi product (chapters 4–5)."""
    nba = automata.degeneralize(ltl.gnba(ltl.negate(phi), set(ts.label.values())))
    product, accepting = automata.product(ts, nba)
    find_cycle = search.tarjan if tarjan else search.nested_dfs
    witness = find_cycle(product, accepting)
    if witness is None:
        return None
    prefix, loop = witness
    return [s for s, _ in prefix], [s for s, _ in loop]


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m mc")
    commands = parser.add_subparsers(dest="command", required=True)
    states = commands.add_parser("states", help="print reachable states")
    states.add_argument("model", type=Path)
    verify = commands.add_parser("check", help="check an LTL property")
    verify.add_argument("model", type=Path)
    verify.add_argument("formula")
    verify.add_argument("--fair", action="store_true", help="assume weak fairness")
    verify.add_argument("--tarjan", action="store_true", help="use Tarjan SCC search")
    verify.add_argument("--dot", type=Path, help="write a counterexample as DOT")
    args = parser.parse_args()

    try:
        ts, count = load(args.model)
        if args.command == "states":
            for state in ts.states:
                print(state)
            return

        tree = ltl.parse(args.formula)
        if args.fair:
            tree = fairness.weak_fairness(tree, count)
        witness = check(ts, ltl.basic(tree), tarjan=args.tarjan)
        if witness is None:
            print("HOLDS")
        else:
            print("VIOLATED")
            print(search.format_lasso(witness))
            if args.dot:
                dot.write_dot(witness, args.dot)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
