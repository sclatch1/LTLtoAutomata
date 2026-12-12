# Person 5 — Marina
# What to be ready to explain
# Trace the hand-made GNBA and check the acceptance counter with Azzam.
# Explain how the tests catch parser, initial-letter, DFS and loop-output errors.

import pytest

from mc import automata, dot, ltl, search
from mc.__main__ import check
from mc.structures import AP, And, GNBA, Next, Not, TS, TrueF, Until


def test_precedence():
    assert ltl.basic(ltl.parse("a & X b")) == And(AP("a"), Next(AP("b")))


@pytest.mark.parametrize("text", ["", "(a", "a b", "a U", "a + b"])
def test_invalid_formula(text):
    with pytest.raises(ValueError):
        ltl.parse(text)


def test_two_acceptance_sets():
    empty = frozenset()
    graph = GNBA({0, 1}, {0}, {(0, empty): {1}, (1, empty): {0}},
                 [{0}, {1}], empty)
    nba = automata.degeneralize(graph)
    assert nba.init == {(0, 0)}
    assert nba.accept == {(0, 0)}
    assert nba.trans[(0, 0), empty] == {(1, 1)}
    assert nba.trans[(1, 1), empty] == {(0, 0)}
    assert nba.trans[(1, 0), empty] == {(0, 0)}


def test_initial_letter_and_next():
    labels = {0: frozenset({"extra"}), 1: frozenset({"a"})}
    ts = TS({0, 1}, {0}, {0: {1}, 1: {1}}, labels, frozenset({"a", "extra"}))
    assert check(ts, ltl.basic(ltl.parse("!a & X a"))) is None
    assert check(ts, AP("a")) is not None


def test_search_and_dot(tmp_path):
    edges = {0: {1}, 1: {2}, 2: {1}, 3: {3}}
    ts = TS(set(edges), {0}, edges, {s: frozenset() for s in edges}, frozenset())
    assert search.invariant(ts, lambda s: s != 3)
    assert search.invariant_path(ts, lambda s: s != 2) == [0, 1, 2]
    assert search.nested_dfs(ts, {0, 3}) is None
    witness = search.nested_dfs(ts, {1})
    assert witness == ([0, 1], [1, 2, 1])
    output = tmp_path / "loop.dot"
    dot.write_dot(witness, output)
    assert "n2 -> n1" in output.read_text()


def test_tarjan_sccs_and_emptiness():
    # 0 -> 1 -> 2 -> 1 (nontrivial SCC {1, 2}), 0 -> 3 (trivial SCC {3}), 4 -> 4 (unreachable)
    edges = {0: {1, 3}, 1: {2}, 2: {1}, 3: set(), 4: {4}}
    ts = TS(set(edges), {0}, edges, {s: frozenset() for s in edges}, frozenset())
    sccs = search.tarjan_sccs(ts)
    assert {frozenset(comp) for comp in sccs} == {frozenset({0}), frozenset({1, 2}), frozenset({3})}
    nontrivial = [comp for comp in sccs if search.is_nontrivial(ts, comp)]
    assert [set(comp) for comp in nontrivial] == [{1, 2}]

    assert search.tarjan_emptiness(ts, {0, 3, 4}) is None
    assert search.tarjan_emptiness(ts, {1}) == ([0, 1], [1, 2, 1])

    # Self-loop SCC
    loop_ts = TS({0}, {0}, {0: {0}}, {0: frozenset()}, frozenset())
    assert search.is_nontrivial(loop_ts, [0])
    assert search.tarjan_emptiness(loop_ts, {0}) == ([0], [0, 0])


def test_nested_dfs_shared_inner_visited_non_anchor_cycle():
    # Outer stack path 0 -> 1 -> 2 -> 0 where 2 is accepting and closes cycle at ancestor 1
    edges = {0: {1}, 1: {2}, 2: {1}}
    ts = TS({0, 1, 2}, {0}, edges, {s: frozenset() for s in edges}, frozenset())
    witness = search.nested_dfs(ts, {2})
    assert witness is not None
    prefix, loop = witness
    assert prefix[0] == 0
    assert loop[0] == loop[-1]
    assert 2 in loop


def test_on_the_fly_and_gpvw_match_standard_pipeline():
    labels = {0: frozenset(), 1: frozenset({"b"}), 2: frozenset({"a", "b"}), 3: frozenset({"a"})}
    edges = {0: {1, 3}, 1: {2}, 2: {3}, 3: {0, 2}}
    ts = TS(set(labels), {0}, edges, labels, frozenset({"a", "b"}))

    for text, expected_holds in [
        ("G (a -> (!b U (a & b)))", False),
        ("G (b -> F a)", True),
        ("F (a & b)", False),
    ]:
        phi = ltl.basic(ltl.parse(text))
        for algo in ("ndfs", "tarjan", "shortest", "on_the_fly"):
            for tableau in ("elementary", "gpvw"):
                assert (check(ts, phi, algo=algo, tableau=tableau) is None) == expected_holds


def test_to_hoa_format():
    phi = ltl.basic(ltl.parse("a U b"))
    nba = automata.degeneralize(ltl.gnba(phi))
    hoa = dot.to_hoa(nba)
    assert hoa.startswith("HOA: v1\n")
    assert 'AP: 2 "a" "b"' in hoa
    assert "Acceptance: 1 Inf(0)" in hoa
    assert hoa.strip().endswith("--END--")

    trivial_nba = automata.degeneralize(ltl.gnba(ltl.basic(ltl.parse("true"))))
    trivial_hoa = dot.to_hoa(trivial_nba)
    assert "AP: 0\n" in trivial_hoa
    assert "[t]" in trivial_hoa


def test_parser_edge_cases_and_state_invariants():
    assert ltl.basic(ltl.parse("!!a")) == AP("a")
    assert ltl.basic(ltl.parse("  (  a  )  ")) == AP("a")
    assert ltl.basic(ltl.parse("true")) == TrueF()
    assert ltl.basic(ltl.parse("false")) == Not(TrueF())

    # G F a -> b binds G(F(a)) tighter than ->
    imp_tree = ltl.parse("G F a -> b")
    assert imp_tree.token == "->"
    assert imp_tree.children[0].token == "G"

    # a U b U c associates to the right: a U (b U c)
    until_tree = ltl.parse("a U b U c")
    assert ltl.basic(until_tree) == Until(AP("a"), Until(AP("b"), AP("c")))

    # a | b & c binds & tighter than |
    or_and_tree = ltl.parse("a | b & c")
    assert or_and_tree.token == "|"
    assert or_and_tree.children[1].token == "&"

    for bad in ["   ", "()", "U a", "a &"]:
        with pytest.raises(ValueError):
            ltl.parse(bad)

    state_tree = ltl.parse("!(a & !b) -> (c | false)")
    assert ltl.syntax_atoms(state_tree) == frozenset({"a", "b", "c"})
    assert ltl.eval_state_syntax(state_tree, frozenset({"a", "c"})) is True
    assert ltl.eval_state_syntax(state_tree, frozenset({"a", "b"})) is False

    for temporal in ["X a", "F a", "G a", "a U b"]:
        with pytest.raises(ValueError, match="Temporal operator"):
            ltl.eval_state_syntax(ltl.parse(temporal), frozenset({"a"}))
