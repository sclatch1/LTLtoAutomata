"""Optional NiceGUI frontend for the explicit-state LTL checker."""

import base64
import json
import shutil
import subprocess
from pathlib import Path

from . import automata, fairness, ltl, search
from .__main__ import load
from .structures import NBA, TS, State

MODELS = Path(__file__).resolve().parents[1] / "models"
names = ["semaphore", "hyman", "peterson", "traffic_light", "ping_pong_handshake"]


def analyse(name: str, source: str, fair: bool) -> tuple[TS, NBA, TS, search.Lasso | None]:
    """Search the product for a Büchi counterexample with Tarjan (chapter 4)."""
    if name not in names:
        raise ValueError("Unknown model")
    tree = ltl.parse(source)
    ts, count = load(MODELS / f"{name}.py")
    if fair:
        tree = fairness.weak_fairness(tree, count)
    negated = ltl.negate(ltl.basic(tree))
    nba = automata.degeneralize(ltl.gnba(negated, set(ts.label.values())))
    product, accepting = automata.product(ts, nba)
    return ts, nba, product, search.tarjan(product, accepting)


def state_text(state: State) -> str:
    locations, values, last = state
    variables = ", ".join(f"{key}={value}" for key, value in values)
    if last is None:
        actor = "initial"
    elif isinstance(last, int):
        actor = f"last P{last}"
    else:
        actor = "last " + " + ".join(f"P{i}" for i in last)
    return f"{', '.join(locations)} · {variables} · {actor}"


def graph_dot(graph: TS | NBA, step: tuple | None) -> str:
    """Draw states and highlight the current transition of the lasso."""
    ids = {s: i for i, s in enumerate(graph.states)}
    lines = ["digraph G {", "rankdir=LR;"]
    for s, i in ids.items():
        label = state_text(s) if isinstance(graph, TS) else f"q{i} · round {s[1]}"
        shape = "doublecircle" if isinstance(graph, NBA) and s in graph.accept else "ellipse"
        color = "lightblue" if step and s == step[0] else "white"
        lines.append(f'n{i} [label={json.dumps(label, ensure_ascii=False)}, shape={shape}, '
                     f'style=filled, fillcolor={color}];')
        if s in graph.init:
            lines.append(f'start{i} [shape=point]; start{i} -> n{i};')
    for key, targets in graph.trans.items():
        if isinstance(graph, NBA):
            s, letter = key
            label = ", ".join(sorted(letter)) or "∅"
        else:
            s, letter, label = key, None, ""
        for t in targets:
            color = "blue" if step == (s, t, letter) else "gray"
            lines.append(f'n{ids[s]} -> n{ids[t]} [label="{label}", color={color}];')
    return "\n".join(lines + ["}"])


def graph_image(dot: str, graph: str) -> str:
    svg = subprocess.run(
        [dot, "-Tsvg"], input=graph.encode(), capture_output=True, check=True, timeout=5
    ).stdout
    return "data:image/svg+xml;base64," + base64.b64encode(svg).decode("ascii")


def page() -> None:
    from nicegui import ui

    dot = shutil.which("dot")
    ts = automaton = None
    steps = []
    prefix_size = index = 0

    def graph_view(title):
        with ui.card().classes("min-w-0 w-full gap-0 p-0"):
            ui.label(title).classes("px-4 py-3 font-semibold")
            return (
                ui.image().props("fit=contain")
                .props(f'alt="{title}"')
                .classes("block w-full max-w-full object-contain")
                .style("height: auto; max-height: 440px")
            )

    def show_step() -> None:
        model_step = automaton_step = None
        previous.set_enabled(bool(steps) and index > 0)
        following.set_enabled(bool(steps) and index + 1 < len(steps))
        repeat.set_enabled(bool(steps) and index + 1 == len(steps))
        detail.set_visibility(bool(steps))
        if steps:

            (s, q), (t, r) = steps[index]
            letter = automata.match_letter(ts.label[t], automaton.ap)
            model_step = s, t, None
            automaton_step = q, r, letter
            if index < prefix_size:
                position.set_text(f"Prefix step {index + 1} of {prefix_size}")
            else:
                position.set_text(f"Loop step {index - prefix_size + 1} of {len(steps) - prefix_size}")

            action = "Deadlock stutter" if "deadlock" in ts.label[s] else f"P{t[2]} moves"
            move.set_text(f"{action} · {state_text(s)} → {state_text(t)}")
            guard.set_text("Destination letter · " + (", ".join(sorted(letter)) or "∅"))
            status = "accepting" if r in automaton.accept else "non-accepting"
            acceptance.set_text(f"Destination automaton state is {status} · round {r[1]}")
        else:
            position.set_text("")

        if dot and automaton is not None:
            graph_status.set_text("")
            graphs.set_visibility(True)
            for graph, step, image in [(ts, model_step, ts_image), (automaton, automaton_step, ba_image)]:
                if len(graph.states) > 100 or sum(map(len, graph.trans.values())) > 300:
                    image.set_visibility(False)
                    graph_status.set_text("Graphs over 100 states or 300 edges are hidden.")
                    continue
                try:
                    image.set_source(graph_image(dot, graph_dot(graph, step)))
                    image.set_visibility(True)
                except (OSError, subprocess.SubprocessError):
                    image.set_visibility(False)
                    graph_status.set_text("Graphviz could not render a graph.")

    def run_check() -> None:
        nonlocal ts, automaton, steps, prefix_size, index
        source = formula.value or ""
        try:
            ts, automaton, product, witness = analyse(model.value, source, fair.value)
        except ValueError as error:
            automaton = None
            steps = []
            result.set_text(f"Cannot check · {error}")
            output.set_visibility(False)
            show_step()
            return
        prefix, loop = witness or ([], [])
        steps = list(zip(prefix, prefix[1:])) + list(zip(loop, loop[1:]))
        prefix_size = max(0, len(prefix) - 1)
        index = 0
        result.set_text("VIOLATED · Counterexample found" if witness else "HOLDS · No counterexample found")
        assumption = "with weak fairness" if fair.value else "without fairness"
        parsed.set_text(f"{model.value} · {source} · {assumption}")
        normalized.set_text(f"{len(ts.states)} model states · {len(automaton.states)} Büchi states · "
                            f"{len(product.states)} reachable product states")
        explanation.clear()
        with explanation:
            if witness:
                ui.label(f"Tarjan found a reachable accepting cycle. Follow {prefix_size} prefix "
                         f"steps once, then repeat the {len(loop) - 1} loop steps forever.")
            else:
                ui.label("Tarjan found no reachable strongly connected component with both "
                         "an accepting state and a cycle.")
        output.set_visibility(True)
        show_step()

    def go_to(step: int) -> None:
        nonlocal index
        if 0 <= step < len(steps):
            index = step
            show_step()

    with ui.column().classes("w-full gap-4"):
        ui.label("LTL model checker").classes("text-2xl font-semibold")
        with ui.row().classes("w-full items-center gap-4"):
            model = ui.select(list(names), value="semaphore", label="Model").classes("w-40")
            formula = ui.input("LTL property", value="G !(crit0 & crit1)").classes("w-80 max-w-full")
            formula.on("keydown.enter", run_check)
            fair = ui.checkbox("Weak fairness", value=False)
            ui.button("Check", on_click=run_check)
        result = ui.label().classes("text-lg font-semibold").props('role="status"')
        with ui.card().classes("w-full sticky top-0 z-10"):
            with ui.row().classes("w-full items-center"):
                previous = ui.button("Previous", on_click=lambda: go_to(index - 1))
                following = ui.button("Next", on_click=lambda: go_to(index + 1))
                repeat = ui.button("Repeat loop", on_click=lambda: go_to(prefix_size))
                position = ui.label().classes("font-semibold")
        with ui.column().classes("w-full gap-3") as output:
            with ui.expansion("Cycle explanation", value=True).classes("w-full"):
                explanation = ui.column().classes("w-full gap-1")
            parsed = ui.label().classes("font-mono")
            normalized = ui.label().classes("font-mono")
            with ui.card().classes("w-full gap-2") as detail:
                move = ui.label()
                guard = ui.label()
                acceptance = ui.label()
            graph_status = ui.label("" if dot else "Install Graphviz to display the graphs.")
            with ui.column().classes("w-full gap-4") as graphs:
                ts_image = graph_view("Transition system")
                ba_image = graph_view("Counterexample automaton")
            graphs.set_visibility(bool(dot))
    run_check()


def main() -> None:
    from nicegui import ui

    ui.run(page, host="127.0.0.1", title="LTL model checker", reload=False, show=True)


if __name__ == "__main__":
    main()
