# Person 5 — Marina
# What to be ready to explain
# Explain why testing and taking the semaphore must be atomic.
# Derive mutual exclusion and count the eight configurations before tracking last moves.

"""Binary semaphore. Testing and taking the semaphore form one atomic edge."""

from mc.model import ProgramGraph

INIT_VARS = {"sem": 1}


def process(i: int) -> ProgramGraph:
    idle, wait, crit = f"idle{i}", f"wait{i}", f"crit{i}"
    return ProgramGraph({idle, wait, crit}, idle, [
        (idle, lambda v: True, dict, wait),
        (wait, lambda v: v["sem"] == 1, lambda v: {**v, "sem": 0}, crit),
        (crit, lambda v: True, lambda v: {**v, "sem": 1}, idle),
    ])


PROCESSES = [process(0), process(1)]
