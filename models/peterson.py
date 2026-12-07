# Person 5 — Marina
# What to be ready to explain
# Trace both flags and turn when both processes request entry.
# Explain mutual exclusion and demonstrate how an idle process can starve
# a waiting peer without weak fairness. Compare the two CLI verdicts.

"""Peterson mutual exclusion. A process may stay in its noncritical section."""

from mc.model import ProgramGraph

INIT_VARS = {"flag0": 0, "flag1": 0, "turn": 0}


def process(i: int) -> ProgramGraph:
    j = 1 - i
    mine, other = f"flag{i}", f"flag{j}"
    idle, request, wait, crit = f"idle{i}", f"request{i}", f"wait{i}", f"crit{i}"
    return ProgramGraph({idle, request, wait, crit}, idle, [
        (idle, lambda v: True, dict, idle),
        (idle, lambda v: True, lambda v: {**v, mine: 1}, request),
        (request, lambda v: True, lambda v: {**v, "turn": j}, wait),
        (wait, lambda v: not v[other] or v["turn"] == i, dict, crit),
        (crit, lambda v: True, lambda v: {**v, mine: 0}, idle),
    ])


PROCESSES = [process(0), process(1)]
