# Person 1 — Victor
# What to be ready to explain
# Trace one guarded edge and explain how its action changes shared variables.
# Show how unfolding one graph generalizes to interleaving several graphs.
# Explain hashable states, sorted valuations, BFS and the visited set.
# Derive location, en_i and last_i labels. Explain why the semaphore has
# eight configurations but 15 states when we remember the last mover.
# Explain why a deadlock gets a warning, a label and an artificial self-loop.

"""Program graphs and transition systems (Baier and Katoen, chapter 2)."""

import warnings
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

from .structures import Letter, State, TS

Variables = dict[str, int]
Guard = Callable[[Variables], bool]
Action = Callable[[Variables], Variables]
Edge = tuple[str, Guard, Action, str]

# Locations in process order, shared valuation, index of the last process to move.
ModelState = tuple[tuple[str, ...], tuple[tuple[str, int], ...], int | None]


@dataclass
class ProgramGraph:
    """Program graph with edges (source, guard, action, target), chapter 2."""

    locations: set[str]
    initial: str
    edges: list[Edge]

    def __post_init__(self) -> None:
        if self.initial not in self.locations:
            raise ValueError(f"Unknown initial location: {self.initial}")
        for source, _, _, target in self.edges:
            if source not in self.locations or target not in self.locations:
                raise ValueError(f"Unknown location in edge {source} -> {target}")


def unfold(graph: ProgramGraph, initial: Variables) -> TS:
    """Unfold one program graph using the single-process case (chapter 2)."""
    return interleave([graph], initial)


def interleave(processes: list[ProgramGraph], initial: Variables) -> TS:
    """Explore reachable interleavings, taking one enabled edge at a time (chapter 2)."""
    starts = tuple(graph.initial for graph in processes)
    start: ModelState = (starts, tuple(sorted(initial.items())), None)
    ts = TS({start}, {start}, {}, {}, frozenset())
    pending = deque([start])
    ap = {"deadlock"}
    for i, graph in enumerate(processes):
        ap.update(graph.locations)
        ap.update({f"en_{i}", f"last_{i}"})

    while pending:
        state = pending.popleft()
        locations, values, last = state
        variables = dict(values)
        enabled: set[int] = set()
        successors: set[State] = set()

        for i, graph in enumerate(processes):
            for source, guard, action, target in graph.edges:
                if source != locations[i] or not guard(variables):
                    continue
                enabled.add(i)
                next_locations = list(locations)
                next_locations[i] = target
                next_values = tuple(sorted(action(variables).items()))
                successor = (tuple(next_locations), next_values, i)
                successors.add(successor)
                if successor not in ts.states:
                    ts.states.add(successor)
                    pending.append(successor)

        # The artificial loop is not a process move and enables no process.
        if not successors:
            warnings.warn(f"Deadlock at {state}, adding a self-loop", stacklevel=2)
            successors.add(state)
        ts.trans[state] = successors
        ts.label[state] = labels(state, enabled, last)

    ts.ap = frozenset(ap)
    return ts


def reachable(ts: TS) -> TS:
    """Restrict an arbitrary transition system to reachable states by BFS (chapter 2)."""
    seen = set(ts.init)
    pending = deque(ts.init)
    while pending:
        state = pending.popleft()
        for successor in ts.trans.get(state, set()):
            if successor not in seen:
                seen.add(successor)
                pending.append(successor)

    trans = {s: set(ts.trans.get(s, set())) for s in seen}
    label = {s: ts.label[s] for s in seen}
    return TS(seen, set(ts.init), trans, label, ts.ap)


def labels(state: ModelState, enabled: set[int], last: int | None) -> Letter:
    """Label locations, enabled processes, the last move and deadlock (chapter 2)."""
    locations, _, _ = state
    props = set(locations)
    props.update(f"en_{i}" for i in enabled)
    if last is not None:
        props.add(f"last_{last}")
    if not enabled:
        props.add("deadlock")
    return frozenset(props)
