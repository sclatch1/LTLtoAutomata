# Person 5 — Marina
# What to be ready to explain
# Draw a lasso by hand and identify the edge that repeats the loop.
# Explain why equal model states can occur at different positions.
# Demonstrate --dot on Hyman and point out the mutual exclusion violation.

import json
from pathlib import Path

from .search import Lasso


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
