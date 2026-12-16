# Person 1 — Victor
# What to be ready to explain
# Trace one guarded edge and explain how its action changes shared variables.
# Show how unfolding one graph generalizes to interleaving several graphs.
# Explain hashable states, sorted valuations, BFS and the visited set.
# Derive location, en_i and last_i labels. Explain why the semaphore has
# eight configurations but 15 states when we remember the last mover.
# Explain why a deadlock gets a warning, a label and an artificial self-loop.
# Explain handshaking: edges with a shared action name in sync move together.

"""Program graphs and transition systems (Baier and Katoen, chapter 2)."""

import itertools
import warnings
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

from .structures import Letter, State, TS

Variables = dict[str, int]
Guard = Callable[[Variables], bool]
Action = Callable[[Variables], Variables]
# An edge is (source, guard, action, target), or (source, name, guard, action, target)
# when it has an action name that can be used for handshaking.
Edge = tuple[str, Guard, Action, str] | tuple[str, str | None, Guard, Action, str]
NamedEdge = tuple[str, str | None, Guard, Action, str]

# One process moves alone (an index), or several move together (a tuple of indices).
Mover = int | tuple[int, ...]
# Locations in process order, shared valuation, the last mover (None at the start).
ModelState = tuple[tuple[str, ...], tuple[tuple[str, int], ...], Mover | None]
# A move: the processes that move, and for each of them (action, target).
Move = tuple[tuple[int, ...], list[tuple[Action, str]]]


def named(edge: Edge) -> NamedEdge:
    """Write an edge as (source, name, guard, action, target); name None = no name."""
    if len(edge) == 4:
        source, guard, action, target = edge
        return source, None, guard, action, target
    if len(edge) == 5:
        return edge
    raise ValueError(f"Edge must have 4 or 5 items, got {len(edge)}")


@dataclass
class ProgramGraph:
    """Program graph with edges (source, [name,] guard, action, target), chapter 2."""

    locations: set[str]
    initial: str
    edges: list[Edge]

    def __post_init__(self) -> None:
        if self.initial not in self.locations:
            raise ValueError(f"Unknown initial location: {self.initial}")
        for edge in self.edges:
            source, _, _, _, target = named(edge)
            if source not in self.locations or target not in self.locations:
                raise ValueError(f"Unknown location in edge {source} -> {target}")


def unfold(graph: ProgramGraph, initial: Variables) -> TS:
    """Unfold one program graph using the single-process case (chapter 2)."""
    return interleave([graph], initial)


def interleave(processes: list[ProgramGraph], initial: Variables) -> TS:
    """Explore reachable interleavings, taking one enabled edge at a time (chapter 2)."""
    return compose(processes, initial, frozenset())


def handshake(processes: list[ProgramGraph], initial: Variables, sync: set[str]) -> TS:
    """Interleave, but edges named by an action in sync are taken together (chapter 2)."""
    return compose(processes, initial, frozenset(sync))


def compose(
    processes: list[ProgramGraph], initial: Variables, sync: frozenset[str] = frozenset()
) -> TS:
    """Reachable states of the processes by BFS: interleaving plus handshaking (chapter 2)."""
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
        moves = alone(processes, locations, variables, sync)
        moves += together(processes, locations, variables, sync)
        enabled: set[int] = set()
        successors: set[State] = set()

        for movers, steps in moves:
            enabled.update(movers)
            successor = take(state, movers, steps)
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


def alone(
    processes: list[ProgramGraph], locations: tuple[str, ...], variables: Variables, sync: frozenset[str]
) -> list[Move]:
    """Interleaving: enabled edges whose action is not in sync move one process (chapter 2)."""
    moves: list[Move] = []
    for i, graph in enumerate(processes):
        for source, name, guard, action, target in map(named, graph.edges):
            if name in sync or source != locations[i] or not guard(variables):
                continue
            moves.append(((i,), [(action, target)]))
    return moves


def together(
    processes: list[ProgramGraph], locations: tuple[str, ...], variables: Variables, sync: frozenset[str]
) -> list[Move]:
    """Handshaking: for an action in sync, every process that has it moves at once (chapter 2)."""
    moves: list[Move] = []
    for name in sorted(sync):
        group = tuple(
            i for i, graph in enumerate(processes)
            if any(named(edge)[1] == name for edge in graph.edges)
        )
        if not group:
            continue
        # For each process in the group: its enabled edges with this name.
        options = [
            [
                (action, target)
                for source, label, guard, action, target in map(named, processes[i].edges)
                if label == name and source == locations[i] and guard(variables)
            ]
            for i in group
        ]
        # One edge per process; no combination if one process is not ready.
        for steps in itertools.product(*options):
            moves.append((group, list(steps)))
    return moves


def take(state: ModelState, movers: tuple[int, ...], steps: list[tuple[Action, str]]) -> ModelState:
    """The successor state after the movers take their edges, in process order."""
    locations, values, _ = state
    next_locations = list(locations)
    variables = dict(values)
    for i, (action, target) in zip(movers, steps):
        next_locations[i] = target
        # A copy, so an action that changes its argument cannot change other states.
        variables = action(dict(variables))
    last: Mover = movers[0] if len(movers) == 1 else movers
    return tuple(next_locations), tuple(sorted(variables.items())), last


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


def labels(state: ModelState, enabled: set[int], last: Mover | None) -> Letter:
    """Label locations, enabled processes, the last move and deadlock (chapter 2)."""
    locations, _, _ = state
    props = set(locations)
    props.update(f"en_{i}" for i in enabled)
    if isinstance(last, int):
        props.add(f"last_{last}")
    elif last is not None:
        props.update(f"last_{i}" for i in last)
    if not enabled:
        props.add("deadlock")
    return frozenset(props)
