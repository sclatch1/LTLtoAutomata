# Person 5 — Marina
# Notes for demo:
# - Export ProgramGraph, TS, GNBA, NBA, TS x NBA and counterexamples to Graphviz DOT.
# - Repeated model states stay separate by position (n0, n1, ...).
# - to_hoa() exports NBA to HOA v1 for Spot equivalence checks.

"""Graphviz DOT and HOA exports for all checker stages."""

import json
from collections.abc import Iterable, Sequence
from pathlib import Path

from .ltl import elementary_key, format_elementary
from .model import ProgramGraph
from .search import Lasso, state_key
from .structures import AP, And, GNBA, Letter, NBA, Next, Not, State, TS, TrueF, Until

_BOX = 'shape=box, style="rounded,filled"'


def format_letter(letter: Letter) -> str:
    return "{" + ", ".join(sorted(letter)) + "}" if letter else "∅"


def _is_model_state(s: State) -> bool:
    return (isinstance(s, tuple) and len(s) == 3
            and isinstance(s[0], tuple) and all(isinstance(loc, str) for loc in s[0])
            and isinstance(s[1], tuple) and all(isinstance(kv, tuple) and len(kv) == 2 and isinstance(kv[0], str) for kv in s[1])
            and (s[2] is None or isinstance(s[2], (int, tuple, frozenset))))


def format_model_state(state: State) -> str:
    """Format a ModelState across compact lines for DOT labels."""
    if not _is_model_state(state):
        return str(state)
    locs, vals, last = state
    lines = [", ".join(locs)]
    if vals:
        lines.append(" ".join(f"{k}={v}" for k, v in vals))
    lines.append("init" if last is None else f"last={last}" if isinstance(last, int) else "last=" + ",".join(map(str, sorted(last))))
    return "\n".join(lines)


def _is_elem(x: object) -> bool:
    return isinstance(x, frozenset) and all(isinstance(i, (TrueF, AP, Not, And, Next, Until)) for i in x)


def _is_gpvw(x: object) -> bool:
    return isinstance(x, tuple) and len(x) == 2 and isinstance(x[0], frozenset) and isinstance(x[1], frozenset)


def _wrap(text: str, per_line: int = 3) -> str:
    parts = [p.strip() for p in text.split(",") if p.strip()]
    return text if len(parts) <= per_line else ",\n".join(", ".join(parts[i:i + per_line]) for i in range(0, len(parts), per_line))


def _aut_key(s: State) -> tuple:
    if _is_elem(s):
        return (0, elementary_key(s))
    if isinstance(s, tuple) and len(s) == 2 and isinstance(s[1], int):
        inner, r = s
        return (1, r, (0, elementary_key(inner)) if _is_elem(inner) else (1, state_key(inner)))
    return (2, state_key(s))


def _q(text: str) -> str:
    return json.dumps(text, ensure_ascii=False)


def _add_node(body: list[str], nid: str, label: str, style: str, is_init: bool = False) -> None:
    body.append(f"  {nid} [label={_q(label)}, {style}];")
    if is_init:
        body.extend((f"  __init_{nid} [shape=point, width=0.1];", f"  __init_{nid} -> {nid};"))


def _elem_ids(items: Iterable[State]) -> dict[State, str]:
    return {e: f"q{i}" for i, e in enumerate(sorted({s for s in items if _is_elem(s) or _is_gpvw(s)}, key=_aut_key))}


def _formula_text(state: State) -> str | None:
    if _is_elem(state):
        return _wrap(format_elementary(state), 2)
    return _wrap(format_elementary(state[0]), 2) if _is_gpvw(state) else None


def _write_digraph(dest: Path, title: str, rankdir: str, body: list[str]) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text("\n".join([f"digraph {title} {{", f"  rankdir={rankdir};", *body, "}"]) + "\n", encoding="utf-8")


def _pg_lines(graph: ProgramGraph, prefix: str, indent: str, edge_labels=None) -> list[str]:
    locs = sorted(graph.locations)
    ids = {loc: f"{prefix}_{i}" for i, loc in enumerate(locs)}
    lines = [f"{indent}{prefix}_start [shape=point, width=0.1];", f"{indent}{prefix}_start -> {ids[graph.initial]};"]
    for loc in locs:
        style = 'shape=box, style="rounded,bold"' if loc == graph.initial else "shape=box, style=rounded"
        lines.append(f"{indent}{ids[loc]} [label={_q(loc)}, {style}];")
    for idx, edge in enumerate(graph.edges):
        if isinstance(edge_labels, dict):
            lbl = edge_labels.get(idx, "")
        elif edge_labels is not None and idx < len(edge_labels):
            lbl = edge_labels[idx]
        else:
            lbl = str(edge[1]) if len(edge) == 5 and edge[1] is not None else f"e{idx}"
        lines.append(f"{indent}{ids[edge[0]]} -> {ids[edge[-1]]}" + (f" [label={_q(lbl)}];" if lbl else ";"))
    return lines


def write_program_graph_dot(graph: ProgramGraph, destination: Path, title: str = "program_graph", edge_labels=None) -> None:
    """Export one program graph to DOT."""
    _write_digraph(destination, title, "LR", _pg_lines(graph, "n", "  ", edge_labels))


def write_processes_dot(processes: Sequence[ProgramGraph], destination: Path, names=None, edge_labels=None) -> None:
    """Export all process graphs as clusters in one DOT file."""
    body = []
    for i, g in enumerate(processes):
        name = names[i] if names is not None and i < len(names) else f"Process {i}"
        lbls = edge_labels[i] if edge_labels is not None and i < len(edge_labels) else None
        body.extend([f"  subgraph cluster_{i} {{", f"    label={_q(name)};", *_pg_lines(g, f"p{i}", "    ", lbls), "  }"])
    _write_digraph(destination, "processes", "LR", body)


def write_ts_dot(ts: TS, destination: Path, *, show_fairness_labels: bool = True) -> None:
    """Export a transition system with labels, initial arrows and deadlocks."""
    ordered = sorted(ts.states, key=state_key)
    ids = {s: f"s{i}" for i, s in enumerate(ordered)}
    body: list[str] = []
    for s in ordered:
        lbl = ts.label.get(s, frozenset())
        text = format_model_state(s)
        if _is_model_state(s):
            extra = lbl - set(s[0])
            if not show_fairness_labels:
                extra = {p for p in extra if not p.startswith(("en_", "last_"))}
            if extra:
                text += "\n" + _wrap(", ".join(sorted(extra)), 4)
        else:
            text += "\n" + format_letter(lbl)
        style = (f'{_BOX}, fillcolor="#ffe5e5", color=red' if "deadlock" in lbl else
                 'shape=box, style="rounded,filled,bold", fillcolor="#e8f5e9", color="#2e7d32"' if s in ts.init else
                 "shape=box, style=rounded")
        _add_node(body, ids[s], text, style, s in ts.init)
    body.extend(f"  {ids[s]} -> {ids[t]};" for s in ordered for t in sorted(ts.trans.get(s, ()), key=state_key))
    _write_digraph(destination, "transition_system", "LR", body)


def _group_edges(trans: dict, ordered: list[State], ids: dict[State, str]) -> list[str]:
    grouped: dict[tuple[State, State], list[Letter]] = {}
    for (src, letter), targets in trans.items():
        if src in ids:
            for dst in targets:
                if dst in ids:
                    grouped.setdefault((src, dst), []).append(letter)
    rank = {s: i for i, s in enumerate(ordered)}
    lines = []
    for src, dst in sorted(grouped, key=lambda p: (rank[p[0]], rank[p[1]])):
        parts = [format_letter(lt) for lt in sorted(set(grouped[(src, dst)]), key=lambda lt: (len(lt), sorted(lt)))]
        lbl = ", ".join(parts[:4]) + f"\n(+{len(parts) - 4} more)" if len(parts) > 6 else _wrap(", ".join(parts), 2)
        lines.append(f"  {ids[src]} -> {ids[dst]} [label={_q(lbl)}];")
    return lines


def write_gnba_dot(graph: GNBA, destination: Path) -> None:
    """Export a GNBA with formula sets and acceptance-set tags."""
    ordered = sorted(graph.states, key=_aut_key)
    ids = {s: f"q{i}" for i, s in enumerate(ordered)}
    body: list[str] = []
    for s in ordered:
        acc = [f"F{j}" for j, goal in enumerate(graph.accept) if s in goal]
        txt = _formula_text(s)
        label = (f"{ids[s]}\n{txt}" if txt is not None else str(s)) + ("\n[" + ", ".join(acc) + "]" if acc else "")
        style = (f'{_BOX}, fillcolor="#e8f5e9", color="#2e7d32"' if graph.accept and len(acc) == len(graph.accept) else
                 f'{_BOX}, fillcolor="#eef5ff", color="#1565c0"' if acc else "shape=box, style=rounded")
        if s in graph.init:
            style += ", peripheries=2"
        _add_node(body, ids[s], label, style, s in graph.init)
    _write_digraph(destination, "gnba", "LR", body + _group_edges(graph.trans, ordered, ids))


def write_nba_dot(nba: NBA, destination: Path) -> None:
    """Export an NBA using doublecircle for accepting states."""
    ordered = sorted(nba.states, key=_aut_key)
    ids = {s: f"n{i}" for i, s in enumerate(ordered)}
    e_ids = _elem_ids(s[0] for s in ordered if isinstance(s, tuple) and len(s) == 2)
    body: list[str] = []
    for s in ordered:
        if isinstance(s, tuple) and len(s) == 2 and isinstance(s[1], int):
            inner, rnd = s
            txt, head = _formula_text(inner), f"({e_ids.get(inner, inner)}, #{rnd})"
            label = f"{head}\n{txt}" if txt is not None else head
        else:
            label = str(s)
        style = 'shape=doublecircle, style=filled, fillcolor="#e8f5e9"' if s in nba.accept else "shape=ellipse"
        _add_node(body, ids[s], label, style, s in nba.init)
    _write_digraph(destination, "nba", "LR", body + _group_edges(nba.trans, ordered, ids))


def write_product_dot(product: TS, accepting: set[State], witness: Lasso | None, destination: Path) -> None:
    """Export reachable TS x NBA pairs and highlight any accepting lasso."""
    ordered = sorted(product.states, key=state_key)
    ids = {pair: f"p{i}" for i, pair in enumerate(ordered)}
    e_ids = _elem_ids(pair[1][0] for pair in ordered if isinstance(pair, tuple) and len(pair) == 2 and isinstance(pair[1], tuple) and len(pair[1]) == 2)
    pref_nodes, loop_nodes = (set(witness[0]), set(witness[1])) if witness else (set(), set())
    pref_edges = set(zip(witness[0], witness[0][1:])) if witness else set()
    loop_edges = set(zip(witness[1], witness[1][1:])) if witness else set()

    body: list[str] = []
    for pair in ordered:
        if isinstance(pair, tuple) and len(pair) == 2:
            ts_s, aut = pair
            tag = f"{e_ids.get(aut[0], aut[0])}#{aut[1]}" if isinstance(aut, tuple) and len(aut) == 2 and isinstance(aut[1], int) else e_ids.get(aut, str(aut))
            label = f"{format_model_state(ts_s)}\n[{tag}]"
        else:
            label = str(pair)
        base = "shape=doublecircle, style=filled" if pair in accepting else _BOX
        pal = ('fillcolor="#e3f2fd", color=blue' if pair in loop_nodes else
               'fillcolor="#fff3e0", color=darkorange' if pair in pref_nodes else
               "fillcolor=white, color=gray65, fontcolor=gray45" if witness is not None else
               'fillcolor="#e8f5e9"' if pair in accepting else "fillcolor=white")
        _add_node(body, ids[pair], label, f"{base}, {pal}", pair in product.init)

    for src in ordered:
        for dst in sorted(product.trans.get(src, ()), key=state_key):
            e = (src, dst)
            attr = " [color=blue, penwidth=2.5]" if e in loop_edges else " [color=darkorange, penwidth=2.0]" if e in pref_edges else " [color=gray65]" if witness else ""
            body.append(f"  {ids[src]} -> {ids[dst]}{attr};")
    _write_digraph(destination, "product", "LR", body)


def _write_trace_dot(route: Sequence[State], entry: int | None, destination: Path, title: str) -> None:
    body = ["  __start [shape=point, width=0.1];", "  __start -> n0;"]
    for i, state in enumerate(route):
        pal = ('fillcolor="#ffe5e5", color=red, penwidth=2' if entry is None and i == len(route) - 1 else
               'fillcolor="#e3f2fd", color=blue, penwidth=2' if entry is not None and i == entry else
               'fillcolor="#f5f9ff", color=blue' if entry is not None and i > entry else
               'fillcolor="#e8f5e9", color="#2e7d32"' if i == 0 else 'fillcolor="#fff8e1", color=darkorange')
        body.append(f"  n{i} [label={_q(format_model_state(state))}, {_BOX}, {pal}];")
        if entry is not None and i >= entry:
            body.append(f"  n{i} -> n{i + 1 if i + 1 < len(route) else entry} [color=blue, penwidth=2];")
        elif i + 1 < len(route):
            body.append(f"  n{i} -> n{i + 1} [color=darkorange, penwidth=1.5];")
    _write_digraph(destination, title, "TB", body)


def write_dot(witness: Lasso, destination: Path) -> None:
    """Draw a counterexample lasso by position (prefix in orange, loop in blue)."""
    prefix, loop = witness
    _write_trace_dot(prefix + loop[1:-1], len(prefix) - 1, destination, "counterexample")


def write_path_dot(route: Sequence[State], destination: Path) -> None:
    """Draw a finite invariant counterexample path in DOT."""
    _write_trace_dot(route, None, destination, "invariant_counterexample")


def to_hoa(nba: NBA) -> str:
    """Export NBA in HOA v1 format for Spot cross-checks."""
    ordered = sorted(nba.states, key=_aut_key)
    ids = {s: i for i, s in enumerate(ordered)}
    aps = sorted(nba.ap)
    lines = ["HOA: v1", f"States: {len(ordered)}", *(f"Start: {ids[s]}" for s in sorted(nba.init, key=ids.__getitem__)),
             f"AP: {len(aps)}" + ("" if not aps else " " + " ".join(_q(p) for p in aps)),
             "Acceptance: 1 Inf(0)", "properties: trans-labels explicit-labels state-acc", "--BODY--"]

    outgoing: dict[State, list[tuple[Letter, list[int]]]] = {s: [] for s in ordered}
    for (src, lt), targets in nba.trans.items():
        if src in ids and (dsts := sorted(ids[t] for t in targets if t in ids)):
            outgoing[src].append((lt, dsts))

    for s in ordered:
        lines.append(f"State: {ids[s]}" + (" {0}" if s in nba.accept else ""))
        for lt, dsts in sorted(outgoing[s], key=lambda item: (len(item[0]), sorted(item[0]))):
            guard = "[t]" if not aps else "[" + "&".join(str(k) if aps[k] in lt else f"!{k}" for k in range(len(aps))) + "]"
            lines.extend(f"{guard} {dst}" for dst in dsts)
    lines.append("--END--")
    return "\n".join(lines) + "\n"
