# Person 4 — Dmytro
# What to be ready to explain
# Trace invariant DFS and reconstruct a violating path from predecessors.
# Explain outer DFS postorder and the inner search for a nonempty return path.
# Show why a reachable accepting cycle suffices, including a self-loop.
# Split a witness into a finite prefix and a loop that can repeat forever.
# Discuss the cost of repeating the inner search for each accepting state.

"""Invariant and accepting-cycle searches (chapters 3 and 4)."""

from collections.abc import Callable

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


def format_lasso(witness: Lasso) -> str:
    """Display the prefix and repeating loop of a counterexample."""
    prefix, loop = witness
    lines = ["Prefix:"]
    lines.extend(f"  {state}" for state in prefix)
    lines.append("Loop (repeat):")
    lines.extend(f"  {state}" for state in loop)
    return "\n".join(lines)
