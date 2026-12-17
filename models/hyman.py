# FILE: models/hyman.py (Marina)
#
# THEORY — HYMAN'S ALGORITHM (1966):
# A famous, FLAWED attempt to simplify Dekker's mutual exclusion algorithm for
# two processes. In this project, it serves as a negative benchmark: it violates
# the safety property G !(crit0 & crit1), so the model checker must catch the
# bug and produce a counterexample (visualizable as a lasso via --dot).
#
# WHY IT FAILS (atomicity gap / race condition / TOCTOU):
# Pseudocode for process i:
#   flag[i] = 1
#   while turn != i:
#       while flag[1-i] == 1: pass
#       turn = i
#   // critical section (crit)
#   flag[i] = 0
#
# Checking the other process's flag (`flag[1-i] == 0`) and claiming the turn
# (`turn = i`) are TWO SEPARATE atomic steps under interleaving semantics.
# A process can be preempted between them: the other process enters its critical
# section, and when the first process resumes, it overwrites `turn` based on a
# stale read and enters `crit` as well.

"""Hyman mutual exclusion. Checking the other flag and writing turn are separate."""

# Import ProgramGraph (Principles of Model Checking, Chapter 2), which models
# a single process via control locations and transitions with guards and effects
# on shared variables.
from mc.model import ProgramGraph

# Initial values of shared memory variables:
# - flag0, flag1: intent flags (0 = not interested, 1 = wants to enter critical section)
# - turn:         whose turn it currently is (0 or 1); initially favors process 0.
INIT_VARS = {"flag0": 0, "flag1": 0, "turn": 0}


def process(i: int) -> ProgramGraph:
    # Variable names for process `i` (0 or 1) and its partner `1 - i`:
    # - for i=0: mine="flag0", other="flag1"
    # - for i=1: mine="flag1", other="flag0"
    mine, other = f"flag{i}", f"flag{1 - i}"

    # Control locations (program counter states) for process `i`:
    # - idle{i}:   non-critical section (not trying to enter)
    # - wait{i}:   evaluating the `while turn != i` loop condition
    # - spin{i}:   busy-waiting until `flag[other] == 0`
    # - assign{i}: THE ATOMICITY GAP! Process has observed `flag[other] == 0`,
    #              but has NOT yet executed `turn = i`
    # - crit{i}:   critical section (at most one process should be here at a time)
    idle, wait, crit = f"idle{i}", f"wait{i}", f"crit{i}"
    spin, assign = f"spin{i}", f"assign{i}"

    # Construct ProgramGraph(locations, initial_location, transitions).
    # Each transition is a tuple: (source, guard(v), effect(v), target).
    # Note: passing `dict` as the effect means no variables change (returns a copy of `v`).
    return ProgramGraph({idle, wait, spin, assign, crit}, idle, [

        # 1. idle -> wait: Express intent to enter (`flag[i] = 1`).
        #    Always enabled; creates a new variable valuation with `mine` set to 1.
        (idle, lambda v: True, lambda v: {**v, mine: 1}, wait),

        # 2. wait -> crit: Exit the `while` loop and ENTER THE CRITICAL SECTION.
        #    Enabled when `turn == i`. Shared variables remain unchanged (`dict`).
        (wait, lambda v: v["turn"] == i, dict, crit),

        # 3. wait -> spin: Enter the `while` loop body when `turn != i`.
        #    Not this process's turn, so it must wait for the other flag to clear.
        (wait, lambda v: v["turn"] != i, dict, spin),

        # 4. spin -> assign: READ the other process's flag (`flag[other] == 0`).
        #    Enabled when the other flag is 0 (`not v[other]`).
        #    FIRST HALF OF THE GAP: the read has happened, but `turn` is not updated yet.
        (spin, lambda v: not v[other], dict, assign),

        # 5. assign -> wait: WRITE the turn (`turn = i`) and re-check the `while` guard.
        #    SECOND HALF OF THE GAP: if preempted at `assign`, the other process may have
        #    entered `crit` in the meantime, yet this delayed write still takes effect.
        (assign, lambda v: True, lambda v: {**v, "turn": i}, wait),

        # 6. crit -> idle: Leave the critical section and lower the flag (`flag[i] = 0`).
        (crit, lambda v: True, lambda v: {**v, mine: 0}, idle),
    ])


# The two concurrent processes to be composed via interleaving (PG_0 ||| PG_1)
# and unfolded into a single transition system TS(PG_0 ||| PG_1).
PROCESSES = [process(0), process(1)]
