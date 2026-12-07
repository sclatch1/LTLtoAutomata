# Person 5 — Marina
# What to be ready to explain
# Justify each expected verdict and explain the two semaphore counts.
# Demonstrate why Peterson progress depends on fairness.

from pathlib import Path

import pytest

from mc import fairness, ltl
from mc.__main__ import check, load

MODELS = Path(__file__).resolve().parents[1] / "models"
MUTEX = "G !(crit0 & crit1)"
PROGRESS = "G (wait1 -> F crit1)"


def test_semaphore_size():
    ts, _ = load(MODELS / "semaphore.py")
    # Figure 3.6 counts locations and semaphore values. Our fairness labels
    # distinguish histories with different last movers at the same configuration.
    configurations = {(locations, values) for locations, values, last in ts.states}
    assert len(configurations) == 8
    assert len(ts.states) == 15


@pytest.mark.parametrize("name, text, fair, holds", [
    ("semaphore", MUTEX, False, True),
    ("hyman", MUTEX, False, False),
    ("peterson", MUTEX, False, True),
    ("peterson", PROGRESS, False, False),
    ("peterson", PROGRESS, True, True),
])
def test_property(name, text, fair, holds):
    ts, count = load(MODELS / f"{name}.py")
    tree = ltl.parse(text)
    if fair:
        tree = fairness.weak_fairness(tree, count)
    assert (check(ts, ltl.basic(tree)) is None) == holds
