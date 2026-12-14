"""GUI checks use the same product and acceptance conventions as the CLI."""

import pytest

from mc.gui import analyse


def test_gui_counterexample():
    ts, nba, product, witness = analyse("hyman", "G !(crit0 & crit1)", False)
    assert witness is not None
    prefix, loop = witness
    assert prefix[0] in product.init
    assert prefix[-1] == loop[0] == loop[-1]
    assert len(loop) > 1
    assert any(q in nba.accept for _, q in loop)
    for route in (prefix, loop):
        for (s, q), (t, r) in zip(route, route[1:]):
            assert t in ts.trans[s]
            assert r in nba.trans[q, ts.label[t] & nba.ap]


def test_gui_fairness():
    formula = "G (wait1 -> F crit1)"
    assert analyse("peterson", formula, False)[-1] is not None
    assert analyse("peterson", formula, True)[-1] is None


def test_gui_invalid_formula():
    with pytest.raises(ValueError):
        analyse("semaphore", "G (", False)
