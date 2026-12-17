# Person 4 — Dmytro
# What to be ready to explain
# Walk through both commands and identify each module in the pipeline.
# Explain why we negate the property after adding any fairness assumption.
# Connect an accepting product cycle to VIOLATED and its absence to HOLDS.
# Show how the witness becomes a model trace and when DOT output is written.

"""Command-line entry point."""  # Module docstring: this file runs when you call `python -m mc`.

import argparse  # Standard library parser for command-line arguments and subcommands.
import runpy  # Lets us execute a model file (a Python script) and collect its global variables.
from pathlib import Path  # Path objects for the model file and the optional DOT output file.

from . import automata, dot, fairness, ltl, model, search  # Every stage of the checking pipeline.
from .structures import Formula, TS  # Shared types: an LTL formula AST and a transition system.


def load(path: Path) -> tuple[TS, int]:  # Turns a model file into a TS plus the number of processes.
    """Load a trusted model and request its reachable transition system."""  # Model files run as code, so only trusted ones.
    data = runpy.run_path(str(path))  # Execute the model script; returns a dict of its global names.
    processes = data["PROCESSES"]  # The list of program graphs, one per concurrent process.
    if not processes:  # An empty list means the model was never filled in.
        raise ValueError(f"{path} defines no processes. Fill in PROCESSES first.")  # main() reports this and exits with code 1.
    # Optional: action names that processes must take together (handshaking).
    sync = frozenset(data.get("SYNC_ACTIONS", ()))  # Synchronised action names; empty means pure interleaving.
    ts = model.compose(processes, data["INIT_VARS"], sync)  # Build the reachable TS from processes and initial shared variables.
    return ts, len(processes)  # The process count is needed later to generate en_i / last_i fairness conditions.


def check(ts: TS, phi: Formula, *, tarjan: bool = False) -> search.Lasso | None:  # Model check phi; None means it holds.
    """Request a counterexample to phi using the Büchi product (chapters 4–5)."""  # Automata-theoretic approach: TS ⊨ φ iff TS ⊗ A¬φ has no accepting cycle.
    nba = automata.degeneralize(ltl.gnba(ltl.negate(phi), set(ts.label.values())))  # Negate phi, build its GNBA (only for letters the model uses), then convert it to an NBA.
    product, accepting = automata.product(ts, nba)  # Reachable product graph of (model state, automaton state) pairs, plus the pairs whose automaton state accepts.
    find_cycle = search.tarjan if tarjan else search.nested_dfs  # Pick the cycle search: Tarjan SCCs with --tarjan, nested DFS by default.
    witness = find_cycle(product, accepting)  # Look for a reachable cycle through an accepting pair.
    if witness is None:  # No accepting cycle: no model trace satisfies ¬phi.
        return None  # So phi holds on every trace.
    prefix, loop = witness  # The lasso: a finite path to the cycle, and the cycle itself.
    return [s for s, _ in prefix], [s for s, _ in loop]  # Drop the automaton component so only model states remain (a model trace).


def main() -> None:  # Parse the command line and run the requested command.
    parser = argparse.ArgumentParser(prog="python -m mc")  # Top-level parser; prog sets the name shown in help messages.
    commands = parser.add_subparsers(dest="command", required=True)  # Subcommands; the chosen one is stored in args.command.
    states = commands.add_parser("states", help="print reachable states")  # Subcommand `states`: list reachable states.
    states.add_argument("model", type=Path)  # Its single argument: path to the model file.
    verify = commands.add_parser("check", help="check an LTL property")  # Subcommand `check`: verify an LTL formula.
    verify.add_argument("model", type=Path)  # First argument: path to the model file.
    verify.add_argument("formula")  # Second argument: the LTL formula as text, e.g. "G !(crit0 & crit1)".
    verify.add_argument("--fair", action="store_true", help="assume weak fairness")  # Flag: only consider weakly fair paths.
    verify.add_argument("--tarjan", action="store_true", help="use Tarjan SCC search")  # Flag: use Tarjan instead of nested DFS.
    verify.add_argument("--dot", type=Path, help="write a counterexample as DOT")  # Optional output path for a Graphviz drawing of the counterexample.
    args = parser.parse_args()  # Read sys.argv; argparse prints usage and exits on invalid input.

    try:  # Turn expected errors into a clean message instead of a traceback.
        ts, count = load(args.model)  # Both commands need the transition system, so load it first.
        if args.command == "states":  # `states` command:
            for state in ts.states:  # go through every reachable state
                print(state)  # and print it, one per line.
            return  # Done; nothing more to do for `states`.

        tree = ltl.parse(args.formula)  # `check` command: parse the formula text into a syntax tree.
        if args.fair:  # With --fair, wrap the property in the fairness assumption
            tree = fairness.weak_fairness(tree, count)  # giving (fair -> phi), BEFORE negation, so a counterexample is fair & !phi.
        witness = check(ts, ltl.basic(tree), tarjan=args.tarjan)  # Rewrite F/G/|/->/<-> to basic LTL, then search for a counterexample.
        if witness is None:  # No counterexample was found:
            print("HOLDS")  # the property is satisfied by every (fair) trace.
        else:  # A counterexample lasso was found:
            print("VIOLATED")  # the property fails,
            print(search.format_lasso(witness))  # and we print the prefix and the repeating loop.
            if args.dot:  # DOT is written only when the property is violated and --dot was given.
                dot.write_dot(witness, args.dot)  # Save the lasso as a Graphviz file.
    except (OSError, ValueError) as error:  # Missing or unreadable file, bad formula syntax, or an empty model.
        parser.exit(1, f"{error}\n")  # Print the message to stderr and exit with status 1.


if __name__ == "__main__":  # True when the file is run directly rather than imported.
    main()  # Start the command-line program.
