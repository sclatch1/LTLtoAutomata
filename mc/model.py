# Person 1 — Victor
# Notes for demo:
# - compose() handles both interleaving and synchronous handshaking.
# - State = (locations, sorted_vars, last_mover) to support en_i and last_i labels.
# - Deadlock states get a warning, "deadlock" label and a self-loop.

"""Program graphs and transition systems (Baier and Katoen, chapter 2)."""

import itertools
import warnings
from collections import deque
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from .structures import Letter, State, TS

Variables = dict[str, int]
Guard = Callable[[Variables], bool]
Action = Callable[[Variables], Variables]
SimpleEdge = tuple[str, Guard, Action, str]
SyncEdge = tuple[str, str | None, Guard, Action, str]
Edge = SimpleEdge | SyncEdge

LastMover = int | tuple[int, ...] | None
ModelState = tuple[tuple[str, ...], tuple[tuple[str, int], ...], LastMover]


def unpack_edge(edge: Edge) -> SyncEdge:
    """Normalize a 4-tuple edge or 5-tuple labeled edge to (src, label, guard, action, dst)."""
    if len(edge) == 4:
        src, guard, action, dst = edge
        return src, None, guard, action, dst
    if len(edge) == 5:
        return edge
    raise ValueError(f"Edge must have 4 or 5 items, got {len(edge)}")


@dataclass
class ProgramGraph:
    """Program graph with edges (source, [label,] guard, action, target)."""

    locations: set[str]
    initial: str
    edges: list[Edge]

    def __post_init__(self) -> None:
        if self.initial not in self.locations:
            raise ValueError(f"Unknown initial location: {self.initial}")
        for edge in self.edges:
            src, _, _, _, dst = unpack_edge(edge)
            if src not in self.locations or dst not in self.locations:
                raise ValueError(f"Unknown location in edge {src} -> {dst}")


def unfold(graph: ProgramGraph, initial: Variables) -> TS:
    """Unfold one program graph into a transition system."""
    return interleave([graph], initial)


def interleave(processes: list[ProgramGraph], initial: Variables) -> TS:
    """Explore reachable interleavings, taking one enabled edge at a time."""
    return compose(processes, initial, frozenset())


def handshake(processes: list[ProgramGraph], initial: Variables, sync: set[str] | frozenset[str]) -> TS:
    """Compose processes with synchronous handshaking on actions in sync."""
    return compose(processes, initial, sync)


def compose(
    processes: list[ProgramGraph],
    initial: Variables,
    sync: set[str] | frozenset[str] = frozenset(),
) -> TS:
    """Unfold processes with interleaving and handshaking over sync (chapter 2)."""
    sync_set = frozenset(sync)
    unpacked = [[unpack_edge(e) for e in g.edges] for g in processes]
    participants = {
        act: [i for i, edges in enumerate(unpacked) if any(lbl == act for _, lbl, _, _, _ in edges)]
        for act in sorted(sync_set)
    }

    start: ModelState = (tuple(g.initial for g in processes), tuple(sorted(initial.items())), None)
    ts = TS({start}, {start}, {}, {}, frozenset())
    pending = deque([start])

    ap = {"deadlock"}
    for i, g in enumerate(processes):
        ap.update(g.locations, {f"en_{i}", f"last_{i}"})

    while pending:
        state = pending.popleft()
        locations, values, last = state
        variables = dict(values)
        enabled: set[int] = set()
        successors: set[State] = set()

        def step(movers: tuple[int, ...], chosen: Sequence[tuple[Action, str]]) -> None:
            enabled.update(movers)
            locs = list(locations)
            env = dict(variables)
            for idx, (action, target) in zip(movers, chosen):
                locs[idx] = target
                env = action(dict(env))
            who: LastMover = movers[0] if len(movers) == 1 else movers
            succ = (tuple(locs), tuple(sorted(env.items())), who)
            successors.add(succ)
            if succ not in ts.states:
                ts.states.add(succ)
                pending.append(succ)

        for i, edges in enumerate(unpacked):
            for src, lbl, guard, action, dst in edges:
                if (lbl is None or lbl not in sync_set) and src == locations[i] and guard(variables):
                    step((i,), [(action, dst)])

        for act, group in participants.items():
            if len(group) < 2:
                continue
            choices = [
                [(action, dst) for src, lbl, guard, action, dst in unpacked[i]
                 if lbl == act and src == locations[i] and guard(variables)]
                for i in group
            ]
            if all(choices):
                for combo in itertools.product(*choices):
                    step(tuple(group), combo)

        if not successors:
            warnings.warn(f"Deadlock at {state}, adding a self-loop", stacklevel=2)
            successors.add(state)
        ts.trans[state] = successors
        ts.label[state] = labels(state, enabled, last)

    ts.ap = frozenset(ap)
    return ts


def reachable(ts: TS) -> TS:
    """Keep only states reachable from ts.init using BFS."""
    seen = set(ts.init)
    pending = deque(ts.init)
    while pending:
        state = pending.popleft()
        for succ in ts.trans.get(state, set()):
            if succ not in seen:
                seen.add(succ)
                pending.append(succ)
    return TS(seen, set(ts.init), {s: set(ts.trans.get(s, set())) for s in seen},
              {s: ts.label[s] for s in seen}, ts.ap)


def labels(state: ModelState, enabled: set[int], last: LastMover) -> Letter:
    """Build state label with locations, en_i, last_i and deadlock."""
    props = set(state[0]) | {f"en_{i}" for i in enabled}
    if isinstance(last, int):
        props.add(f"last_{last}")
    elif last is not None:
        props.update(f"last_{i}" for i in last)
    if not enabled:
        props.add("deadlock")
    return frozenset(props)
