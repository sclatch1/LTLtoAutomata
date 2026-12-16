# Person 5 — Marina
# What to be ready to explain
# Draw a lasso by hand and identify the edge that repeats the loop.
# Explain why equal model states can occur at different positions.
# Demonstrate --dot on Hyman and point out the mutual exclusion violation.
# Explain how to_hoa writes our NBA in the HOA format so Spot can read it.

import json
from pathlib import Path

from .search import Lasso
from .structures import NBA, Letter, State


def write_dot(witness: Lasso, destination: Path) -> None:
    """Draw a lasso by position so repeated model states remain distinguishable."""
    prefix, loop = witness
    route = prefix + loop[1:-1]
    entry = len(prefix) - 1
    lines = ["digraph counterexample {", "  rankdir=TB;"]
    for i, state in enumerate(route):
        label = json.dumps(str(state), ensure_ascii=False)
        lines.append(f"  n{i} [label={label}];")
        target = i + 1 if i + 1 < len(route) else entry
        style = ' [color=blue, penwidth=2]' if i >= entry else ''
        lines.append(f"  n{i} -> n{target}{style};")
    destination.write_text("\n".join(lines) + "\n}\n", encoding="utf-8")


def guard(letter: Letter, aps: list[str]) -> str:
    """HOA edge label for one letter: each proposition is true (k) or false (!k)."""
    if not aps:
        return "[t]"
    return "[" + "&".join(str(k) if p in letter else f"!{k}" for k, p in enumerate(aps)) + "]"


def to_hoa(nba: NBA) -> str:
    """Write an NBA in the HOA v1 text format, so Spot can compare languages (chapter 4)."""
    states = sorted(nba.states, key=repr)
    ids = {s: i for i, s in enumerate(states)}
    aps = sorted(nba.ap)
    lines = ["HOA: v1", f"States: {len(states)}"]
    lines += [f"Start: {ids[s]}" for s in sorted(nba.init, key=repr)]
    lines.append(f"AP: {len(aps)}" + "".join(" " + json.dumps(p) for p in aps))
    # State-based Büchi acceptance: a run must visit set 0 infinitely often.
    lines += ["Acceptance: 1 Inf(0)", "properties: trans-labels explicit-labels state-acc", "--BODY--"]
    outgoing: dict[State, list[tuple[str, int]]] = {s: [] for s in states}
    for (source, letter), targets in nba.trans.items():
        outgoing[source] += [(guard(letter, aps), ids[t]) for t in targets]
    for s in states:
        lines.append(f"State: {ids[s]}" + (" {0}" if s in nba.accept else ""))
        lines += [f"{label} {target}" for label, target in sorted(outgoing[s])]
    lines.append("--END--")
    return "\n".join(lines) + "\n"
