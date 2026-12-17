# FILE: models/peterson.py (Marina)
#
# THEORY — PETERSON'S ALGORITHM (1981):
# A classic, CORRECT mutual exclusion algorithm for two processes using shared
# variables (`flag0`, `flag1`, `turn`). Unlike Hyman's algorithm, it satisfies:
#   1. Mutual exclusion (safety):    G !(crit0 & crit1)
#   2. Starvation freedom (liveness): G (wait0 -> F crit0)  — under weak fairness.
#
# Pseudocode for process i (with peer j = 1 - i):
#   flag[i] = 1          # announce intent to enter
#   turn = j             # politely yield priority to the other process
#   while flag[j] == 1 and turn == j: pass
#   // critical section (crit)
#   flag[i] = 0          # release intent
#
# Modeling detail: the explicit self-loop `idle -> idle` represents a process
# choosing to stay in its non-critical section indefinitely. This allows the
# model checker to expose unfair scheduler starvation without weak fairness.

"""Peterson mutual exclusion. A process may stay in its noncritical section."""

# Import ProgramGraph (Principles of Model Checking, Chapter 2), which models
# a single process via control locations and guarded transitions over shared variables.
from mc.model import ProgramGraph

# Initial values of shared memory variables:
# - flag0, flag1: intent flags (0 = not requesting entry, 1 = wants critical section)
# - turn:         tie-breaker variable (0 or 1); gives priority when both flags are 1.
INIT_VARS = {"flag0": 0, "flag1": 0, "turn": 0}


def process(i: int) -> ProgramGraph:
    # Index of the peer process (`j = 1` when `i = 0`, and `j = 0` when `i = 1`).
    j = 1 - i

    # Variable names for this process's flag (`mine`) and the peer's flag (`other`).
    mine, other = f"flag{i}", f"flag{j}"

    # Control locations (program counter states) for process `i`:
    # - idle{i}:    non-critical section (not requesting entry)
    # - request{i}: has set `flag[i] = 1`, about to politely yield `turn = j`
    # - wait{i}:    waiting to enter `crit{i}` (busy-wait condition checked on exit)
    # - crit{i}:    critical section (at most one process may be here at a time)
    idle, request, wait, crit = f"idle{i}", f"request{i}", f"wait{i}", f"crit{i}"

    # Construct ProgramGraph(locations, initial_location, transitions).
    # Each transition is a tuple: (source, guard(v), effect(v), target).
    # Note: `dict` as the effect means variables remain unchanged (returns a copy of `v`).
    return ProgramGraph({idle, request, wait, crit}, idle, [

        # 1. idle -> idle: Stay in the non-critical section (self-loop).
        #    Always enabled; changes no variables. Models a process that does local work
        #    without ever requesting the critical section (and can hog an unfair scheduler).
        (idle, lambda v: True, dict, idle),

        # 2. idle -> request: Announce intent to enter (`flag[i] = 1`).
        #    Always enabled; sets this process's flag to 1 before touching `turn`.
        (idle, lambda v: True, lambda v: {**v, mine: 1}, request),

        # 3. request -> wait: Politely yield priority to the peer (`turn = j`).
        #    Always enabled; sets `turn` to the OTHER process `j` and enters the waiting state.
        (request, lambda v: True, lambda v: {**v, "turn": j}, wait),

        # 4. wait -> crit: Enter the critical section.
        #    Enabled iff EITHER the peer is not interested (`not v[other]`, i.e., flag[j] == 0)
        #    OR it is this process's turn (`v["turn"] == i`).
        (wait, lambda v: not v[other] or v["turn"] == i, dict, crit),

        # 5. crit -> idle: Leave the critical section and lower the intent flag (`flag[i] = 0`).
        #    Always enabled; unblocks the peer if it is waiting in `wait{j}`.
        (crit, lambda v: True, lambda v: {**v, mine: 0}, idle),
    ])


# The two concurrent processes to be composed via interleaving (PG_0 ||| PG_1)
# and unfolded into a single transition system TS(PG_0 ||| PG_1).
PROCESSES = [process(0), process(1)]
