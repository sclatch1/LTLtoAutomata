# Person 3 — Azzam
# Notes for demo:
# - degeneralize(): turns GNBA acceptance sets into round-robin NBA copies.
# - product(): builds reachable TS x NBA pairs, reading destination labels on moves.
# - on_the_fly_check(): runs nested DFS directly on (s, q) pairs without pre-building product.

"""Büchi automata, products and on-the-fly emptiness check (chapter 4)."""

from .search import Lasso, _nested_dfs, state_key
from .structures import GNBA, Letter, NBA, Prop, State, TS


def degeneralize(graph: GNBA) -> NBA:
    """Convert GNBA to NBA using a round-robin acceptance counter."""
    goals = graph.accept or [graph.states]
    states = set()
    trans = {}
    for i, goal in enumerate(goals):
        states.update((q, i) for q in graph.states)
        for (q, letter), targets in graph.trans.items():
            j = (i + 1) % len(goals) if q in goal else i
            trans[(q, i), letter] = {(r, j) for r in targets}
    return NBA(states, {(q, 0) for q in graph.init}, trans, {(q, 0) for q in goals[0]}, graph.ap)


def match_letter(label: Letter, ap: frozenset[Prop]) -> Letter:
    """Project a TS state label onto the automaton alphabet."""
    return label & ap


def product(ts: TS, nba: NBA) -> tuple[TS, set[State]]:
    """Explore reachable TS x NBA states, reading each state's label on entry."""
    letters = {s: match_letter(label, nba.ap) for s, label in ts.label.items()}
    initial = {(s, r) for s in ts.init for q in nba.init for r in nba.trans.get((q, letters[s]), ())}
    result = TS(set(initial), initial, {}, {}, ts.ap)
    accepting = set()
    pending = sorted(initial, key=state_key)
    while pending:
        pair = pending.pop()
        s, q = pair
        result.label[pair] = ts.label[s]
        if q in nba.accept:
            accepting.add(pair)
        successors = set()
        for t in sorted(ts.trans.get(s, ()), key=state_key):
            for r in sorted(nba.trans.get((q, letters[t]), ()), key=state_key):
                succ = (t, r)
                successors.add(succ)
                if succ not in result.states:
                    result.states.add(succ)
                    pending.append(succ)
        result.trans[pair] = successors
    return result, accepting


def on_the_fly_check(ts: TS, nba: NBA) -> Lasso | None:
    """Check TS x NBA emptiness lazily without building the whole product first."""
    cache: dict[tuple[State, State], list[State]] = {}

    def succs(pair: State) -> list[State]:
        if pair not in cache:
            s, q = pair
            cache[pair] = [
                (t, r)
                for t in sorted(ts.trans.get(s, ()), key=state_key)
                for r in sorted(nba.trans.get((q, match_letter(ts.label[t], nba.ap)), ()), key=state_key)
            ]
        return cache[pair]

    roots = sorted(
        {(s, r) for s in ts.init for q in nba.init
         for r in nba.trans.get((q, match_letter(ts.label[s], nba.ap)), ())},
        key=state_key,
    )
    return _nested_dfs(roots, succs, lambda pair: pair[1] in nba.accept)
