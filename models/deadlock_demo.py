# Person 5 — Marina
# What to be ready to explain
# Show how a terminal location (done) triggers a deadlock warning and self-loop.
# Explain why G !deadlock fails while F deadlock also fails (the retry loop avoids done).

"""Toy workflow with a normal retry loop and a terminal deadlock branch."""

from mc.model import ProgramGraph

INIT_VARS: dict[str, int] = {}

PROCESSES = [
    ProgramGraph(
        {"start", "step1", "done"},
        "start",
        [
            ("start", lambda v: True, dict, "step1"),
            ("step1", lambda v: True, dict, "start"),
            ("step1", lambda v: True, dict, "done"),
        ],
    )
]

