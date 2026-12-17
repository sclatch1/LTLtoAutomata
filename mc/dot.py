# FILE: mc/dot.py (Marina)
# This file handles two export and visualization tasks:
# 1. write_dot() — writes a counterexample (lasso) as a DOT graph for Graphviz
#    (which can be rendered to .svg for slides and manual inspection).
# 2. guard() and to_hoa() — serialize our Nondeterministic Büchi Automaton
#    (NBA) into the standard HOA v1 format so that the Spot library can read it
#    and verify language equivalence against its own automata.

# We use `json` simply as a clean, safe way to wrap strings in double quotes
# and properly escape special characters (e.g., \", \n) for both DOT and HOA.
import json

# `Path` from `pathlib` provides convenient file I/O (e.g., `.write_text()`).
from pathlib import Path

# Type imports from other project modules:
# - Lasso: counterexample type, a tuple `(prefix, loop)` where both are lists of states.
from .search import Lasso

# - NBA: Büchi automaton structure (states, init, ap, trans, accept).
# - Letter: one symbol from the alphabet Σ = 2^AP (the set of atomic propositions
#   that hold true at a given step).
# - State: type representing a single model or automaton state.
from .structures import NBA, Letter, State


def write_dot(witness: Lasso, destination: Path) -> None:
    """Draw a lasso by position so repeated model states remain distinguishable."""

    # STEP 1: Unpack the counterexample (lasso) into two lists of states:
    # - prefix: path from the initial state up to the loop entry state INCLUSIVE, e.g., [A, B, C]
    # - loop:   cycle starting and ending at the loop entry state, e.g., [C, D, E, C]
    prefix, loop = witness

    # STEP 2: Combine all unique POSITIONS along the path into a single list `route`.
    # Slicing `loop[1:-1]` drops:
    # - the first element of `loop` (index 0), because state C is already at the end of `prefix`,
    # - the last element of `loop` (index -1), because returning to C will be drawn as a back-edge,
    #   not as a new duplicate node.
    # Example: [A, B, C] + [D, E] => route = [A, B, C, D, E].
    # Edge case (self-loop, loop=[C, C]): loop[1:-1] is [], so route = [A, B, C].
    route = prefix + loop[1:-1]

    # STEP 3: Record the index of the loop entry node in `route`.
    # Since `prefix` ends with the entry state (C), its index is `len(prefix) - 1`.
    # For prefix = [A, B, C], entry = 2 (node n2).
    entry = len(prefix) - 1

    # STEP 4: Start building the DOT (Graphviz) output as a list of text lines.
    # - "digraph counterexample {" -> declares a directed graph
    # - "  rankdir=TB;"            -> sets Top-to-Bottom layout direction
    lines = ["digraph counterexample {", "  rankdir=TB;"]

    # STEP 5: Iterate over every step of the path using its position index `i` (0, 1, 2, ...).
    # IMPORTANT THEORY: Node IDs are `n0`, `n1`, `n2`..., NOT the state names!
    # Why? Because the same model state can appear multiple times along a counterexample
    # (in the product TS × NBA, it was paired with different Büchi automaton states).
    # Naming nodes by state value would cause Graphviz to merge them into one node and break the lasso.
    for i, state in enumerate(route):

        # Convert the state object to a string and safely wrap it in quotes (e.g., "(crit, wait)").
        # `ensure_ascii=False` keeps Unicode symbols readable instead of escaping them as \uXXXX.
        label = json.dumps(str(state), ensure_ascii=False)

        # Declare node `n{i}` with its visible display label.
        # Example line:   n0 [label="A"];
        lines.append(f"  n{i} [label={label}];")

        # Determine the target node for the outgoing edge from `n{i}`:
        # - if `i` is NOT the last element of `route`, point to the next position (i + 1),
        # - if `i` IS the last element of `route`, point back to `entry` — this is the
        #   back-edge that closes and repeats the infinite loop of the lasso!
        target = i + 1 if i + 1 < len(route) else entry

        # Edge styling:
        # - edges belonging to the loop (from `entry` onward, including the back-edge)
        #   are highlighted in thick blue (`color=blue, penwidth=2`),
        # - prefix edges (`i < entry`) keep the default thin black style.
        style = ' [color=blue, penwidth=2]' if i >= entry else ''

        # Add the directed edge from n{i} to n{target} with the chosen style.
        # Examples:
        #   n0 -> n1;
        #   n4 -> n2 [color=blue, penwidth=2];
        lines.append(f"  n{i} -> n{target}{style};")

    # STEP 6: Join all lines with newlines, close the graph block `}`,
    # and write the resulting .dot file to disk in UTF-8 encoding.
    destination.write_text("\n".join(lines) + "\n}\n", encoding="utf-8")


def guard(letter: Letter, aps: list[str]) -> str:
    """HOA edge label for one letter: each proposition is true (k) or false (!k)."""

    # STEP 1: Edge case — the automaton has no atomic propositions (AP = ∅).
    # In HOA syntax, an unconstrained / always-true transition label is written as "[t]" (true).
    if not aps:
        return "[t]"

    # STEP 2: Build the Boolean conjunction (cube) representing one letter in 2^AP.
    # HOA does not use proposition names on edges; it references them by their 0-based
    # indices matching the `aps` list declared in the `AP:` header.
    # - For each (index k, proposition name p):
    #   * if p is in `letter` (true at this step)   -> emit "k"
    #   * if p is NOT in `letter` (false at this step) -> emit "!k"
    # - Join all literals with "&" (logical AND) and enclose in brackets "[...]".
    # Example: aps = ["crit0", "crit1"], letter = {"crit0"} => "[0&!1]".
    return "[" + "&".join(str(k) if p in letter else f"!{k}" for k, p in enumerate(aps)) + "]"


def to_hoa(nba: NBA) -> str:
    """Write an NBA in the HOA v1 text format, so Spot can compare languages (chapter 4)."""

    # STEP 1: Sort the Büchi automaton states deterministically.
    # We use `key=repr` because NBA states (e.g., tuples or frozensets of LTL formulas from GPVW)
    # are not always directly comparable with `<`, whereas their `repr` strings always are.
    states = sorted(nba.states, key=repr)

    # STEP 2: Assign each state a consecutive integer ID: 0, 1, ..., |Q|-1.
    # The HOA format requires states to be numbered starting from 0.
    ids = {s: i for i, s in enumerate(states)}

    # STEP 3: Sort the set of atomic propositions (AP) alphabetically.
    # This fixes the index mapping: 0 -> aps[0], 1 -> aps[1], etc. (used consistently by `guard`).
    aps = sorted(nba.ap)

    # STEP 4: Start the HOA header:
    # - "HOA: v1"     -> Hanoi Omega-Automata format version 1
    # - "States: <N>" -> total number of states in the automaton
    lines = ["HOA: v1", f"States: {len(states)}"]

    # STEP 5: Emit all initial states (Q_0).
    # An NBA can have multiple initial states, and HOA allows one "Start: <id>" line per initial state.
    lines += [f"Start: {ids[s]}" for s in sorted(nba.init, key=repr)]

    # STEP 6: Declare the atomic propositions as: AP: <count> "p0" "p1" ...
    # `json.dumps(p)` safely wraps each proposition name in double quotes.
    # Example: AP: 2 "crit0" "crit1"
    lines.append(f"AP: {len(aps)}" + "".join(" " + json.dumps(p) for p in aps))

    # STEP 7: Specify the acceptance condition and structural properties for parsers like Spot:
    # - "Acceptance: 1 Inf(0)" -> Büchi acceptance: there is 1 acceptance set (numbered 0),
    #   and an infinite run is accepting iff it visits set 0 infinitely often (Inf(0)).
    # - "properties: trans-labels explicit-labels state-acc":
    #   * trans-labels    -> letter guards like [0&!1] appear on transitions (edges),
    #   * explicit-labels -> each transition explicitly states its Boolean formula,
    #   * state-acc       -> acceptance is state-based (standard NBA from chapter 4), meaning
    #                        the `{0}` mark appears on `State:` lines rather than on edges.
    # - "--BODY--"        -> ends the header and begins the state/transition definitions.
    lines += ["Acceptance: 1 Inf(0)", "properties: trans-labels explicit-labels state-acc", "--BODY--"]

    # STEP 8: Prepare an adjacency list dictionary mapping each state to its outgoing edges.
    # Initializing an empty list for every state ensures dead-end states (no outgoing edges)
    # are still included cleanly.
    outgoing: dict[State, list[tuple[str, int]]] = {s: [] for s in states}

    # STEP 9: Transform the automaton's transition relation `nba.trans` from:
    #   {(source_state, letter): set_of_target_states}
    # into a list of `(hoa_guard_label, target_state_id)` pairs grouped by `source`.
    for (source, letter), targets in nba.trans.items():
        outgoing[source] += [(guard(letter, aps), ids[t]) for t in targets]

    # STEP 10: Emit the body of the automaton: each state followed by its outgoing transitions.
    for s in states:
        # State header: "State: <id>", appending " {0}" if the state is in the accepting set F
        # (`nba.accept`), meaning it belongs to acceptance set 0.
        # Examples: "State: 1 {0}" or "State: 0".
        lines.append(f"State: {ids[s]}" + (" {0}" if s in nba.accept else ""))

        # Emit all outgoing transitions from `s` in the format: "<guard> <target_id>".
        # Sorting `outgoing[s]` ensures completely deterministic output for tests.
        # Example: "[0&!1] 2"
        lines += [f"{label} {target}" for label, target in sorted(outgoing[s])]

    # STEP 11: Close the automaton body with the "--END--" marker.
    lines.append("--END--")

    # STEP 12: Join all lines with newlines, add a trailing newline, and return the HOA string.
    return "\n".join(lines) + "\n"
