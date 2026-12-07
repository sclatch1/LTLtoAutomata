# Person 3 — Azzam
# What to be ready to explain
# Compare NBA and GNBA acceptance on infinite runs.
# Draw a two-set example. Trace the counter, explain when it advances and
# why completing infinitely many rounds preserves acceptance. Cover zero sets.
# Build a product by hand. Project labels onto the automaton propositions,
# consume the initial label once, then read the destination label on each move.
# Explain reachable pairs and how their accepting states feed nested DFS.

"""Büchi automata and reachable products (chapter 4)."""

from .structures import GNBA, Letter, NBA, Prop, State, TS


def degeneralize(graph: GNBA) -> NBA:
    """Track the next acceptance set owed, completing rounds in set zero."""
    goals = graph.accept or [graph.states]
    states = set()
    trans = {}
    for i, goal in enumerate(goals):
        states.update((q, i) for q in graph.states)
        for (q, letter), targets in graph.trans.items():
            j = (i + 1) % len(goals) if q in goal else i
            trans[(q, i), letter] = {(r, j) for r in targets}
    initial = {(q, 0) for q in graph.init}
    accept = {(q, 0) for q in goals[0]}
    return NBA(states, initial, trans, accept, graph.ap)


def match_letter(label: Letter, ap: frozenset[Prop]) -> Letter:
    """Project a state label onto the automaton alphabet."""
    return label & ap


def product(ts: TS, nba: NBA) -> tuple[TS, set[State]]:
    """Explore the reachable product, consuming each TS label on entry."""
    letters = {s: match_letter(label, nba.ap) for s, label in ts.label.items()}
    initial = {(s, r) for s in ts.init for q in nba.init
               for r in nba.trans.get((q, letters[s]), ())}
    result = TS(set(initial), initial, {}, {}, ts.ap)
    accepting = set()
    pending = list(initial)
    while pending:
        pair = pending.pop()
        s, q = pair
        result.label[pair] = ts.label[s]
        if q in nba.accept:
            accepting.add(pair)
        successors = set()
        for t in ts.trans.get(s, ()):
            for r in nba.trans.get((q, letters[t]), ()):
                successor = (t, r)
                successors.add(successor)
                if successor not in result.states:
                    result.states.add(successor)
                    pending.append(successor)
        result.trans[pair] = successors
    return result, accepting
