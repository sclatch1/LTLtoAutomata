# Person 5 — Marina
# What to be ready to explain
# Trace the cyclic red -> green -> yellow -> red transitions on a slide.
# Explain why red appears twice in the TS (init vs returning from yellow with last=0).

"""Toy traffic light controller (single-process cyclic transition system)."""

from mc.model import ProgramGraph

INIT_VARS: dict[str, int] = {}

PROCESSES = [
    ProgramGraph(
        {"red", "green", "yellow"},
        "red",
        [
            ("red", lambda v: True, dict, "green"),
            ("green", lambda v: True, dict, "yellow"),
            ("yellow", lambda v: True, dict, "red"),
        ],
    )
]

