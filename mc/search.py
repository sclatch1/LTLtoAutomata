# Person 4 — Dmytro
# What to be ready to explain
# Trace invariant DFS and reconstruct a violating path from predecessors.
# Explain outer DFS postorder and the inner search for a nonempty return path.
# Show why a reachable accepting cycle suffices, including a self-loop.
# Split a witness into a finite prefix and a loop that can repeat forever.
# Discuss the cost of repeating the inner search for each accepting state.

"""Invariant and accepting-cycle searches (chapters 3 and 4)."""  # Module docstring: graph searches used by the checker.

from collections.abc import Callable, Iterator  # Type hints: a predicate function and a lazy sequence of components.

from .structures import State, TS  # State is any hashable value; TS is the transition system (here usually the product).

# Both paths include their endpoints. The loop repeats its start at the end.
Lasso = tuple[list[State], list[State]]  # (prefix, loop): prefix[-1] == loop[0] == loop[-1]; the path is prefix · loop^ω.


def invariant(ts: TS, valid: Callable[[State], bool]) -> bool:  # True if every reachable state satisfies valid.
    """Check an invariant by depth-first search (chapter 3)."""  # Safety check: no cycle needed, a finite bad path suffices.
    return invariant_path(ts, valid) is None  # The invariant holds exactly when no violating path exists.


def path(parent: dict[State, State], target: State) -> list[State]:  # Rebuild the DFS path from a root to target.
    """Recover a counterexample from DFS predecessors. Roots have no parent."""  # parent[t] = s means "t was discovered from s".
    route = [target]  # Start from the end of the path.
    while target in parent:  # Keep stepping back until we reach a root (a state with no parent entry).
        target = parent[target]  # Move to the predecessor.
        route.append(target)  # Record it; the route is built backwards.
    return list(reversed(route))  # Reverse so the path goes from root to target.


def invariant_path(ts: TS, valid: Callable[[State], bool]) -> list[State] | None:  # Path to a bad state, or None.
    """Return a DFS path to a reachable invariant violation (chapter 3)."""  # Iterative DFS with an explicit stack.
    seen = set(ts.init)  # Initial states count as discovered from the start.
    pending = list(ts.init)  # DFS stack, seeded with the initial states.
    parent = {}  # Predecessor map used to rebuild the counterexample.
    while pending:  # Continue while there are states left to explore.
        s = pending.pop()  # Take the most recently pushed state (LIFO gives depth-first order).
        if not valid(s):  # The invariant fails in this reachable state:
            return path(parent, s)  # return the finite path from an initial state to s.
        for t in ts.trans.get(s, ()):  # Look at every successor of s (no entry means no successors).
            if t not in seen:  # Only states not discovered yet:
                seen.add(t)  # mark t as discovered when pushed, so it is pushed at most once,
                parent[t] = s  # remember that we reached t from s,
                pending.append(t)  # and schedule t for exploration.
    return None  # Every reachable state was valid: the invariant holds.


def cycle(ts: TS, start: State) -> list[State] | None:  # Find a nonempty path from start back to start.
    """Inner DFS looking for a nonempty return path to an accepting state."""  # Used on accepting states of the product.
    pending = [start]  # DFS stack, starting at the candidate state.
    parent = {}  # Predecessors; this dict also acts as the visited set (start is never added).
    while pending:  # Explore until the stack is empty.
        s = pending.pop()  # Next state to expand.
        for t in ts.trans.get(s, ()):  # Look at each outgoing edge s -> t.
            if t == start:  # This edge closes a cycle; it is nonempty because we took a real edge.
                return path(parent, s) + [start]  # start ... s, then back to start (a self-loop gives [start, start]).
            if t not in parent:  # t has not been visited by this inner search yet:
                parent[t] = s  # record how we reached it (also marks it visited),
                pending.append(t)  # and explore it later.
    return None  # Every state reachable from start was explored without returning: no cycle through start.


def nested_dfs(ts: TS, accepting: set[State]) -> Lasso | None:  # Find a reachable accepting cycle, or None.
    """Outer DFS starts a fresh inner DFS at each accepting state in postorder."""  # Cost: O(|accepting| * (N + M)), since visited sets are not shared.
    seen = set()  # States discovered by the outer DFS, shared across all roots.
    parent = {}  # Outer DFS tree; gives the prefix from an initial state.
    for root in ts.init:  # Start an outer DFS from each initial state
        if root in seen:  # unless an earlier DFS already reached it.
            continue  # Skip roots that are already explored.
        seen.add(root)  # Mark the root as discovered.
        stack = [(root, iter(ts.trans.get(root, ())))]  # Frames of (state, iterator over its remaining successors), emulating recursion.
        while stack:  # Continue while some DFS call is still open.
            s, edges = stack[-1]  # Look at the top frame without popping it.
            for t in edges:  # Resume iterating over s's successors where we left off.
                if t not in seen:  # Found an undiscovered successor:
                    seen.add(t)  # mark it discovered,
                    parent[t] = s  # record the tree edge s -> t,
                    stack.append((t, iter(ts.trans.get(t, ()))))  # push a frame for t (like a recursive call),
                    break  # and go back to the while loop to process t first.
            else:  # The for loop ended without break: all successors of s are done, so s is finished (postorder).
                stack.pop()  # Close the "call" for s.
                if s in accepting:  # Only accepting states can witness Büchi acceptance:
                    loop = cycle(ts, s)  # run a fresh inner DFS looking for a cycle back to s.
                    if loop is not None:  # A reachable accepting cycle exists:
                        return path(parent, s), loop  # prefix from an initial state to s, plus the repeating loop.
    return None  # No reachable accepting cycle: the automaton accepts no trace of the model.


def components(ts: TS, parent: dict[State, State]) -> Iterator[set[State]]:  # Yield SCCs one at a time.
    """Find reachable strongly connected components with iterative Tarjan DFS."""  # Also fills parent with the DFS tree.
    index: dict[State, int] = {}  # Discovery number of each state (its DFS preorder position).
    low: dict[State, int] = {}  # Smallest index reachable from the subtree through states that are still active.
    active: set[State] = set()  # States on the Tarjan stack, i.e. whose component is not closed yet (fast membership test).
    stack: list[State] = []  # Tarjan stack of states waiting to be assigned to a component.

    def enter(s: State) -> tuple[State, Iterator[State]]:  # Called when the DFS first discovers s.
        """Record DFS discovery and keep s active until its component closes."""  # Same as the start of a recursive visit.
        index[s] = low[s] = len(index)  # Give s the next number; at first low equals its own index.
        active.add(s)  # s is now on the stack.
        stack.append(s)  # Push s onto the Tarjan stack.
        return s, iter(ts.trans.get(s, ()))  # Return a frame: the state and an iterator over its successors.

    for root in ts.init:  # Run a DFS from each initial state
        if root in index:  # unless it was already discovered.
            continue  # Skip it.
        frames = [enter(root)]  # Explicit call stack, starting with the root's frame.
        while frames:  # Continue while some visit is in progress.
            s, edges = frames[-1]  # Current state and its remaining successors.
            for t in edges:  # Continue through the successors of s.
                if t not in index:  # Undiscovered successor: a tree edge.
                    parent[t] = s  # Record it so a prefix can be rebuilt later.
                    frames.append(enter(t))  # "Recursive call" on t.
                    break  # Process t before the remaining successors of s.
                if t in active:  # Already discovered and still in an open component (back or cross edge inside it):
                    low[s] = min(low[s], index[t])  # s can reach a state at least as old as t.
            else:  # All successors of s are processed:
                # The DFS call ends, but s may still belong to an open component.
                frames.pop()  # Return from the visit of s.
                if frames:  # If s has a DFS parent p,
                    p = frames[-1][0]  # take that parent state
                    low[p] = min(low[p], low[s])  # and pass up what s's subtree can reach (the step after a recursive call returns).
                if low[s] == index[s]:  # Nothing in s's subtree reaches above s: s is the root of an SCC.
                    group = set()  # Collect that component.
                    while True:  # Pop states down to and including s.
                        t = stack.pop()  # Take the top of the Tarjan stack.
                        active.remove(t)  # Its component is now closed.
                        group.add(t)  # Add it to the current component.
                        if t == s:  # Reached the root of the component:
                            break  # the component is complete.
                    yield group  # Hand it to the caller; components come in reverse topological order.


def tarjan(ts: TS, accepting: set[State]) -> Lasso | None:  # Accepting cycle search based on SCCs; linear time overall.
    """Find a Büchi accepting cycle using Tarjan's components (chapter 4)."""  # Accepting cycle exists iff a nontrivial SCC has an accepting state.
    parent: dict[State, State] = {}  # DFS tree filled by components(); used for the prefix.
    for group in components(ts, parent):  # Look at each SCC as soon as it is closed.
        for s in group:  # Look at each state in the component.
            if s not in accepting:  # Non-accepting states cannot witness acceptance.
                continue  # Skip them.
            if len(group) == 1 and s not in ts.trans.get(s, ()):  # A single state without a self-loop is a trivial SCC with no cycle.
                continue  # Skip it.
            # Every state in a cyclic component has a nonempty return path.
            loop = cycle(ts, s)  # So this inner search must find a cycle through s.
            assert loop is not None  # Sanity check of that guarantee.
            return path(parent, s), loop  # Prefix from an initial state to s, plus the loop.
    return None  # No nontrivial SCC contains an accepting state: no counterexample.


def format_lasso(witness: Lasso) -> str:  # Human-readable text for a counterexample.
    """Display the prefix and repeating loop of a counterexample."""  # Read the prefix once, then repeat the loop forever.
    prefix, loop = witness  # Split the lasso into its two parts.
    lines = ["Prefix:"]  # Heading for the finite part.
    lines.extend(f"  {state}" for state in prefix)  # One indented line per prefix state.
    lines.append("Loop (repeat):")  # Heading for the infinitely repeating part.
    lines.extend(f"  {state}" for state in loop)  # One indented line per loop state (the last equals the first).
    return "\n".join(lines)  # Join everything into a single string.
