# FILE: tests/test_models.py (Marina's part)
#
# End-to-end integration tests running our full LTL model-checking pipeline
# across all five models in `models/`:
#   1. semaphore.py           (state-space counts & mutual exclusion)
#   2. hyman.py               (mutual exclusion fails — known bug)
#   3. peterson.py            (mutual exclusion holds; progress needs fairness)
#   4. traffic_light.py       (small 1-process toy model for manual checks/slides)
#   5. ping_pong_handshake.py (handshaking vs. pure interleaving contrast)

# `runpy.run_path` executes a Python file and returns its module globals dict,
# used here to grab `PROCESSES` directly without the file's sync/handshake config.
import runpy
from pathlib import Path

import pytest

from mc import fairness, ltl, model
from mc.__main__ import check, load

# Absolute path to the `models/` directory (one level up from `tests/`).
MODELS = Path(__file__).resolve().parents[1] / "models"

# Classic mutual exclusion (safety): processes 0 and 1 are never both in crit.
MUTEX = "G !(crit0 & crit1)"

# Starvation freedom / progress (liveness) for Process 1:
# whenever Process 1 waits, it eventually enters its critical section.
PROGRESS = "G (wait1 -> F crit1)"


def test_semaphore_size():
    # Load and unfold `models/semaphore.py` into its Transition System `ts`.
    ts, _ = load(MODELS / "semaphore.py")

    # Project out `last_mover` to recover pure textbook (locations, variable values)
    # configurations, matching Baier & Katoen, Figure 3.6 (p. 98).
    # Each of the 2 processes has 3 locations {noncrit, wait, crit}:
    # 3 × 3 = 9 pairs minus the unreachable (crit0, crit1) = 8 configurations.
    configurations = {(locations, values) for locations, values, last in ts.states}
    assert len(configurations) == 8

    # With `last_mover` retained in each state tuple `(locations, values, last)`
    # to support state-based fairness labels (`last_0`, `last_1`), the 8 configurations
    # split by incoming mover history into exactly 15 reachable states.
    assert len(ts.states) == 15


# End-to-end verification matrix covering safety, bugs, and weak-fairness liveness:
# (model_filename, ltl_formula, apply_weak_fairness, expected_verdict)
@pytest.mark.parametrize("name, text, fair, holds", [
    ("semaphore", MUTEX, False, True),     # Binary semaphore guarantees mutual exclusion
    ("hyman", MUTEX, False, False),        # Hyman's algorithm has a race condition (fails)
    ("peterson", MUTEX, False, True),      # Peterson's algorithm guarantees mutual exclusion
    ("peterson", PROGRESS, False, False),  # Without fairness, P0 can starve waiting P1
    ("peterson", PROGRESS, True, True),    # Under weak fairness, P1 is guaranteed progress
])
def test_property(name, text, fair, holds):
    # Load the unfolded TS and number of concurrent processes `count`.
    ts, count = load(MODELS / f"{name}.py")

    # Parse the LTL formula into a high-level Syntax tree.
    tree = ltl.parse(text)

    # If fairness is requested, wrap `phi` into `fair -> phi` using `weak_fairness`.
    if fair:
        tree = fairness.weak_fairness(tree, count)

    # Lower to basic LTL, run the model checker (`None` means no counterexample = holds),
    # and assert that the verdict matches `holds`.
    assert (check(ts, ltl.basic(tree)) is None) == holds


def holds(ts, text: str) -> bool:
    """Convenience helper: returns True iff `ts |= text` (no counterexample found)."""
    return check(ts, ltl.basic(ltl.parse(text))) is None


def test_traffic_light():
    # Load the 1-process toy traffic light cycle: red -> green -> yellow -> red.
    ts, count = load(MODELS / "traffic_light.py")
    assert count == 1

    # 3 colors produce 4 TS states because `red` appears twice with different histories:
    # initial `(("red",), (), None)` and post-yellow `(("red",), (), 0)`.
    assert len(ts.states) == 4

    # The traffic light cycles forever with no deadlocking states.
    assert all("deadlock" not in label for label in ts.label.values())

    # Liveness: every red eventually turns green.
    assert holds(ts, "G (red -> F green)")
    # Next-step order: green is always immediately followed by yellow.
    assert holds(ts, "G (green -> X yellow)")
    # Safety: green and red never hold simultaneously.
    assert holds(ts, "G !(green & red)")
    # Negative sanity check: green IS reachable, so `G !green` must fail.
    assert not holds(ts, "G !green")


def test_ping_pong_handshake():
    # Load the 2-process Client/Server model synchronized via handshaking actions.
    ts, count = load(MODELS / "ping_pong_handshake.py")
    assert count == 2

    # 3 distinct location pairs produce 4 states due to `last_mover`:
    #   1. (idle, ready), last=None    (initial state)
    #   2. (req,  ready), last=0       (Client moves independently to request)
    #   3. (wait, busy),  last=(0, 1)  (synchronized handshake: send_req)
    #   4. (idle, ready), last=(0, 1)  (synchronized handshake: send_ack)
    assert len(ts.states) == 4

    # Synchronous cycle never deadlocks.
    assert all("deadlock" not in label for label in ts.label.values())

    # Handshake invariant: Client is in `wait` if and only if Server is in `busy`.
    assert holds(ts, "G (wait <-> busy)")
    # Liveness: every Client request eventually completes and returns to `idle`.
    assert holds(ts, "G (req -> F idle)")
    # Explicit LTL deadlock-freedom check.
    assert holds(ts, "G !deadlock")


def test_ping_pong_without_handshake():
    # Extract the raw `PROCESSES` list from `ping_pong_handshake.py` (ignoring its sync set)
    # and compose them with pure interleaving instead of handshaking.
    processes = runpy.run_path(str(MODELS / "ping_pong_handshake.py"))["PROCESSES"]
    ts = model.interleave(processes, {})

    # Without synchronization, Client and Server step independently, causing state-space
    # growth (> 4 states) and allowing out-of-sync combinations like `(wait, ready)` or `(idle, busy)`.
    assert len(ts.states) > 4

    # Therefore the lockstep invariant `G (wait <-> busy)` no longer holds!
    assert not holds(ts, "G (wait <-> busy)")
