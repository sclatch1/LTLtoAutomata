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
