# Person 4 — Dmytro
# Notes for demo:
# - invariant_path(): single DFS for state invariants (chapter 3).
# - nested_dfs(): shared two-phase DFS for accepting cycles (chapter 4).
# - tarjan_emptiness(): finds nontrivial SCCs with accepting states.
# - shortest_lasso(): BFS inside SCCs to get a minimal counterexample for slides.

"""Invariant and accepting-cycle searches (chapters 3 and 4)."""

import sys
from collections import deque
from collections.abc import Callable

from .structures import State, TS

Lasso = tuple[list[State], list[State]]


def state_key(value: object) -> tuple:
    """Stable sort key for states, independent of Python hash randomization."""
    if value is None:
        return (0, 0)
    if isinstance(value, int):
        return (1, int(value))
    if isinstance(value, str):
        return (2, value)
    if isinstance(value, (tuple, list)):
        return (3, tuple(state_key(item) for item in value))
    if isinstance(value, (set, frozenset)):
        return (4, tuple(sorted(state_key(item) for item in value)))
    return (5, repr(value))


def _sorted_adj(ts: TS) -> tuple[list[State], dict[State, list[State]], dict[State, tuple]]:
    nodes = set(ts.states) | set(ts.init)
    for targets in ts.trans.values():
        nodes.update(targets)
    keys = {s: state_key(s) for s in nodes}
    return sorted(ts.init, key=keys.__getitem__), {s: sorted(ts.trans.get(s, ()), key=keys.__getitem__) for s in nodes}, keys


def path(parent: dict[State, State], target: State) -> list[State]:
    """Recover a path from predecessor map (roots have no entry)."""
    route = [target]
    while target in parent:
        target = parent[target]
        route.append(target)
    route.reverse()
    return route


def invariant(ts: TS, valid: Callable[[State], bool]) -> bool:
    """Check a state invariant by DFS (chapter 3)."""
    return invariant_path(ts, valid) is None


def invariant_path(ts: TS, valid: Callable[[State], bool]) -> list[State] | None:
    """Return a DFS path to a reachable state violating valid()."""
    roots, adj, _ = _sorted_adj(ts)
    seen = set(roots)
    pending = list(reversed(roots))
    parent: dict[State, State] = {}
    while pending:
        s = pending.pop()
        if not valid(s):
            return path(parent, s)
        for t in reversed(adj[s]):
            if t not in seen:
                seen.add(t)
                parent[t] = s
                pending.append(t)
    return None


def _nested_dfs(
    roots: list[State],
    neighbors: Callable[[State], list[State]],
    is_accepting: Callable[[State], bool],
) -> Lasso | None:
    """Shared two-phase nested DFS for explicit TS and on-the-fly products."""
    seen_outer: set[State] = set()
    on_stack: set[State] = set()
    outer_parent: dict[State, State] = {}
    seen_inner: set[State] = set()

    def inner_dfs(start: State) -> tuple[State, State, dict[State, State]] | None:
        inner_parent: dict[State, State] = {}
        pending = [start]
        while pending:
            u = pending.pop()
            for v in reversed(neighbors(u)):
                if v in on_stack:
                    return v, u, inner_parent
                if v not in seen_inner:
                    seen_inner.add(v)
                    inner_parent[v] = u
                    pending.append(v)
        return None

    for root in roots:
        if root in seen_outer:
            continue
        seen_outer.add(root)
        on_stack.add(root)
        stack = [(root, iter(neighbors(root)))]
        while stack:
            s, edges = stack[-1]
            for t in edges:
                if t not in seen_outer:
                    seen_outer.add(t)
                    on_stack.add(t)
                    outer_parent[t] = s
                    stack.append((t, iter(neighbors(t))))
                    break
            else:
                stack.pop()
                if is_accepting(s):
                    hit = inner_dfs(s)
                    if hit is not None:
                        target, last_inner, inner_parent = hit
                        tail = path(inner_parent, last_inner) + [target]
                        if target == s:
                            return path(outer_parent, s), tail
                        prefix = path(outer_parent, target)
                        return prefix, path(outer_parent, s)[len(prefix) - 1:] + tail[1:]
                    seen_inner.add(s)
                on_stack.remove(s)
    return None


def nested_dfs(ts: TS, accepting: set[State]) -> Lasso | None:
    """Two-phase nested DFS for accepting cycles (chapter 4)."""
    roots, adj, _ = _sorted_adj(ts)
    return _nested_dfs(roots, adj.__getitem__, accepting.__contains__)


def _tarjan(roots: list[State], adj: dict[State, list[State]]) -> list[list[State]]:
    """Classic Tarjan SCC algorithm on states reachable from roots."""
    old_limit = sys.getrecursionlimit()
    sys.setrecursionlimit(max(old_limit, len(adj) + 200))
    index, low, on_stack, stack, sccs = {}, {}, set(), [], []

    def strongconnect(v: State) -> None:
        index[v] = low[v] = len(index)
        stack.append(v)
        on_stack.add(v)
        for w in adj[v]:
            if w not in index:
                strongconnect(w)
                low[v] = min(low[v], low[w])
            elif w in on_stack:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            comp = []
            while True:
                w = stack.pop()
                on_stack.remove(w)
                comp.append(w)
                if w == v:
                    break
            sccs.append(comp)

    try:
        for root in roots:
            if root not in index:
                strongconnect(root)
    finally:
        sys.setrecursionlimit(old_limit)
    return sccs


def tarjan_sccs(ts: TS) -> list[list[State]]:
    """Find strongly connected components reachable from ts.init."""
    roots, adj, _ = _sorted_adj(ts)
    return _tarjan(roots, adj)


def is_nontrivial(ts: TS, scc: list[State]) -> bool:
    """Return True if an SCC contains at least one cycle."""
    return len(scc) > 1 or (len(scc) == 1 and scc[0] in ts.trans.get(scc[0], ()))


def _cyclic_sccs(roots: list[State], adj: dict[State, list[State]]) -> list[list[State]]:
    return [c for c in _tarjan(roots, adj) if len(c) > 1 or (len(c) == 1 and c[0] in adj[c[0]])]


def _bfs_prefixes(roots: list[State], adj: dict[State, list[State]]) -> tuple[dict[State, int], dict[State, State]]:
    dist, parent, queue = {r: 0 for r in roots}, {}, deque(roots)
    while queue:
        s = queue.popleft()
        for t in adj[s]:
            if t not in dist:
                dist[t] = dist[s] + 1
                parent[t] = s
                queue.append(t)
    return dist, parent


def _shortest_cycle(
    adj: dict[State, list[State]],
    start: State,
    max_edges: int | None = None,
    allowed: set[State] | None = None,
) -> list[State] | None:
    """BFS for a shortest nonempty cycle returning to start."""
    parent: dict[State, State] = {}
    depth = {start: 0}
    queue = deque([start])
    while queue:
        s = queue.popleft()
        d = depth[s] + 1
        if max_edges is not None and d > max_edges:
            break
        for t in adj[s]:
            if t == start:
                return path(parent, s) + [start]
            if (allowed is None or t in allowed) and (max_edges is None or d < max_edges) and t not in depth:
                depth[t] = d
                parent[t] = s
                queue.append(t)
    return None


def tarjan_emptiness(ts: TS, accepting: set[State]) -> Lasso | None:
    """Check emptiness via Tarjan SCCs and extract a short lasso in the SCC."""
    roots, adj, keys = _sorted_adj(ts)
    for comp in _cyclic_sccs(roots, adj):
        acc = [s for s in comp if s in accepting]
        if acc:
            dist, parent = _bfs_prefixes(roots, adj)
            anchor = min(acc, key=lambda s: (dist[s], keys[s]))
            loop = _shortest_cycle(adj, anchor, allowed=set(comp))
            assert loop is not None
            return path(parent, anchor), loop
    return None


def shortest_lasso(ts: TS, accepting: set[State]) -> Lasso | None:
    """Find a shortest accepting lasso by BFS inside nontrivial SCCs."""
    roots, adj, keys = _sorted_adj(ts)
    scc_of = {node: set(comp) for comp in _cyclic_sccs(roots, adj) for node in comp}
    candidates = [s for s in accepting if s in scc_of]
    if not candidates:
        return None

    dist, parent = _bfs_prefixes(roots, adj)
    candidates.sort(key=lambda s: (dist[s], keys[s]))
    best, best_edges = None, None
    for anchor in candidates:
        budget = None if best_edges is None else best_edges - dist[anchor] - 1
        if budget is not None and budget < 1:
            break
        loop = _shortest_cycle(adj, anchor, budget, allowed=scc_of[anchor])
        if loop is not None:
            total = dist[anchor] + len(loop) - 1
            if best_edges is None or total < best_edges:
                best_edges, best = total, (path(parent, anchor), loop)
    return best


def format_lasso(witness: Lasso) -> str:
    """Format prefix and repeating loop for CLI output."""
    prefix, loop = witness
    return "\n".join(["Prefix:", *(f"  {s}" for s in prefix), "Loop (repeat):", *(f"  {s}" for s in loop)])
