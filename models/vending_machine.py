# Person 5 — Marina
# What to be ready to explain
# Trace coin insertion and the nondeterministic choice between soda and beer.
# Explain why G (idle -> F beer) fails even with --fair (choice vs fairness).

"""Toy vending machine (Baier and Katoen, chapter 2: branching and variables)."""

from mc.model import ProgramGraph

INIT_VARS = {"coins": 0}

PROCESSES = [
    ProgramGraph(
        {"idle", "paid", "select", "soda", "beer"},
        "idle",
        [
            ("idle", lambda v: v["coins"] == 0, lambda v: {**v, "coins": 1}, "paid"),
            ("paid", lambda v: v["coins"] >= 1, dict, "select"),
            ("select", lambda v: True, lambda v: {**v, "coins": 0}, "soda"),
            ("select", lambda v: True, lambda v: {**v, "coins": 0}, "beer"),
            ("soda", lambda v: True, dict, "idle"),
            ("beer", lambda v: True, dict, "idle"),
        ],
    )
]

