# Person 4 — Dmytro
# What to be ready to explain
# Trace invariant DFS and reconstruct a violating path from predecessors.
# Explain outer DFS postorder and the inner search for a nonempty return path.
# Show why a reachable accepting cycle suffices, including a self-loop.
# Split a witness into a finite prefix and a loop that can repeat forever.
# Discuss the cost of repeating the inner search for each accepting state.

"""Invariant and accepting-cycle searches (chapters 3 and 4)."""

from collections.abc import Callable, Iterator

from .structures import State, TS

# Both paths include their endpoints. The loop repeats its start at the end.
Lasso = tuple[list[State], list[State]]


def invariant(ts: TS, valid: Callable[[State], bool]) -> bool:
    """Check an invariant by depth-first search (chapter 3)."""
    return invariant_path(ts, valid) is None


def path(parent: dict[State, State], target: State) -> list[State]:
    """Recover a counterexample from DFS predecessors. Roots have no parent."""
    route = [target]
    while target in parent:
        target = parent[target]
        route.append(target)
    return list(reversed(route))


def invariant_path(ts: TS, valid: Callable[[State], bool]) -> list[State] | None:
    """Return a DFS path to a reachable invariant violation (chapter 3)."""
    seen = set(ts.init)
    pending = list(ts.init)
    parent = {}
    while pending:
        s = pending.pop()
        if not valid(s):
            return path(parent, s)
        for t in ts.trans.get(s, ()):
            if t not in seen:
                seen.add(t)
                parent[t] = s
                pending.append(t)
    return None


def cycle(ts: TS, start: State) -> list[State] | None:
    """Inner DFS looking for a nonempty return path to an accepting state."""
    pending = [start]
    parent = {}
    while pending:
        s = pending.pop()
        for t in ts.trans.get(s, ()):
            if t == start:
                return path(parent, s) + [start]
            if t not in parent:
                parent[t] = s
                pending.append(t)
    return None


def nested_dfs(ts: TS, accepting: set[State]) -> Lasso | None:
    """Outer DFS starts a fresh inner DFS at each accepting state in postorder."""
    seen = set()
    parent = {}
    for root in ts.init:
        if root in seen:
            continue
        seen.add(root)
        stack = [(root, iter(ts.trans.get(root, ())))]
        while stack:
            s, edges = stack[-1]
            for t in edges:
                if t not in seen:
                    seen.add(t)
                    parent[t] = s
                    stack.append((t, iter(ts.trans.get(t, ()))))
                    break
            else:
                stack.pop()
                if s in accepting:
                    loop = cycle(ts, s)
                    if loop is not None:
                        return path(parent, s), loop
    return None


def components(ts: TS, parent: dict[State, State]) -> Iterator[set[State]]:
    """Find reachable strongly connected components with iterative Tarjan DFS."""
    index: dict[State, int] = {}
    low: dict[State, int] = {}
    active: set[State] = set()
    stack: list[State] = []

    def enter(s: State) -> tuple[State, Iterator[State]]:
        """Record DFS discovery and keep s active until its component closes."""
        index[s] = low[s] = len(index)
        active.add(s)
        stack.append(s)
        return s, iter(ts.trans.get(s, ()))

    for root in ts.init:
        if root in index:
            continue
        frames = [enter(root)]
        while frames:
            s, edges = frames[-1]
            for t in edges:
                if t not in index:
                    parent[t] = s
                    frames.append(enter(t))
                    break
                if t in active:
                    low[s] = min(low[s], index[t])
            else:
                # The DFS call ends, but s may still belong to an open component.
                frames.pop()
                if frames:
                    p = frames[-1][0]
                    low[p] = min(low[p], low[s])
                if low[s] == index[s]:
                    group = set()
                    while True:
                        t = stack.pop()
                        active.remove(t)
                        group.add(t)
                        if t == s:
                            break
                    yield group


def tarjan(ts: TS, accepting: set[State]) -> Lasso | None:
    """Find a Büchi accepting cycle using Tarjan's components (chapter 4)."""
    parent: dict[State, State] = {}
    for group in components(ts, parent):
        for s in group:
            if s not in accepting:
                continue
            if len(group) == 1 and s not in ts.trans.get(s, ()):
                continue
            # Every state in a cyclic component has a nonempty return path.
            loop = cycle(ts, s)
            assert loop is not None
            return path(parent, s), loop
    return None


def format_lasso(witness: Lasso) -> str:
    """Display the prefix and repeating loop of a counterexample."""
    prefix, loop = witness
    lines = ["Prefix:"]
    lines.extend(f"  {state}" for state in prefix)
    lines.append("Loop (repeat):")
    lines.extend(f"  {state}" for state in loop)
    return "\n".join(lines)
