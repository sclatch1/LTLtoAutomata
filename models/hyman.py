# Person 5 — Marina
# What to be ready to explain
# Show an interleaving where both processes enter their critical sections.
# Identify the gap between reading the other flag and writing turn.

"""Hyman mutual exclusion. Checking the other flag and writing turn are separate."""

from mc.model import ProgramGraph

INIT_VARS = {"flag0": 0, "flag1": 0, "turn": 0}


def process(i: int) -> ProgramGraph:
    mine, other = f"flag{i}", f"flag{1 - i}"
    idle, wait, crit = f"idle{i}", f"wait{i}", f"crit{i}"
    spin, assign = f"spin{i}", f"assign{i}"
    return ProgramGraph({idle, wait, spin, assign, crit}, idle, [
        (idle, lambda v: True, lambda v: {**v, mine: 1}, wait),
        (wait, lambda v: v["turn"] == i, dict, crit),
        (wait, lambda v: v["turn"] != i, dict, spin),
        (spin, lambda v: not v[other], dict, assign),
        (assign, lambda v: True, lambda v: {**v, "turn": i}, wait),
        (crit, lambda v: True, lambda v: {**v, mine: 0}, idle),
    ])


PROCESSES = [process(0), process(1)]
