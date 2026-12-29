"""Page 3: how the system works, drawn as diagrams. Explanatory content only."""
import streamlit as st

from ui import components as ui
from ui.theme import COLORS, MODE_COLORS

PRIMARY, MINT, PEACH = COLORS["primary"], COLORS["mint"], COLORS["peach"]
GREY = MODE_COLORS["sequential"]


def node(icon_name: str, title: str, detail: str = "", color: str = "", key: bool = False) -> str:
    style = f' style="--c:{color}"' if color else ""
    small = f"<small>{detail}</small>" if detail else ""
    return (f'<div class="node{" key" if key else ""}"{style}>{ui.icon(icon_name, 17)}'
            f'<div>{title}{small}</div></div>')


def link(label: str = "") -> str:
    """A downward connector, optionally naming what travels along it."""
    return (f'<div class="link label" data-label="{label}"></div>' if label
            else '<div class="link"></div>')


def fan(branches: list, join: bool = True) -> str:
    """Branches drawn side by side between a split line and a joining line."""
    count = len(branches)
    split = (f'<div class="fan" style="--n:{count}">'
             + "".join(f"<div>{link()}{b}</div>" for b in branches) + "</div>")
    if not join:
        return split
    return (split + f'<div class="fan up" style="--n:{count}">'
            + "".join(f"<div>{link()}</div>" for _ in branches) + "</div>" + link())


def canvas(body: str, css: str = "stack", facts: tuple = ()) -> str:
    """facts: (icon, text) chips under the diagram."""
    chips = ""
    if facts:
        chips = '<div class="facts">' + "".join(
            f'<span class="tag" style="--c:{COLORS["muted"]}">{ui.icon(i, 13)} {t}</span>'
            for i, t in facts) + "</div>"
    return f'<div class="canvas"><div class="{css}">{body}</div>{chips}</div>'


def blocks(numbers, color: str) -> str:
    return '<div class="blocks">' + "".join(
        f'<i style="--c:{color}">{n}</i>' for n in numbers) + "</div>"


def lanes(rows: list, color: str) -> str:
    """rows: (label, [(text, relative width), ...])"""
    return '<div class="lanes">' + "".join(
        f'<div class="lane"><b>{label}</b>' + "".join(
            f'<i style="flex:{width};--c:{color}">{text}</i>' for text, width in cells) + "</div>"
        for label, cells in rows) + "</div>"


def pipeline() -> None:
    steps = (("film", "Video input", "MP4 · AVI · MOV", GREY),
             ("network", "Coordinator", "plans and watches", PRIMARY),
             ("split", "Chunking", "frame ranges", PRIMARY),
             ("cpu", "Workers", "decode · filter · encode", MINT),
             ("merge", "Merging", "by chunk index", MINT),
             ("audio", "Audio", "original track", MINT),
             ("check", "Output", "integrity checked", PEACH))
    html = '<div class="wire"></div>'.join(
        f'<div class="step"><div class="orb" style="--c:{color}">{ui.icon(name, 24)}</div>'
        f'<div>{title}<small>{detail}</small></div></div>'
        for name, title, detail, color in steps)
    st.html(canvas(html, "pipe"))


def sequential_diagram() -> str:
    body = (node("cpu", "One process", "reads every frame in order", GREY, True) + link()
            + node("box", "All frames", "one chunk") + blocks(range(8), GREY) + link()
            + node("check", "Output", "audio added", GREY))
    return canvas(body, facts=(("bolt", "Baseline for speedup"), ("layers", "No coordination"),
                               ("alert", "A failure ends the run")))


def parallel_diagram() -> str:
    workers = [f'<div class="machine">{node("cpu", f"Process {n}", "", PRIMARY)}'
               f'{blocks((n - 1, n + 3), PRIMARY)}</div>' for n in range(1, 5)]
    body = (node("network", "Coordinator", "queue of chunks", PRIMARY, True) + link("pipes")
            + fan(workers) + node("merge", "Merge segment files", "in index order"))
    return canvas(body, facts=(("memory", "Separate memory per process"),
                               ("split", "Idle worker takes the next chunk"),
                               ("retry", "Dead process is replaced")))


def distributed_diagram() -> str:
    machines = [
        f'<div class="machine"><em>{name}</em>{node("server", "Ray tasks", "cached video", MINT)}'
        f'{blocks(chunks, MINT)}</div>'
        for name, chunks in (("Head node", (0, 2, 4, 6)), ("Worker node", (1, 3, 5, 7)))]
    body = (node("network", "Coordinator", "ray.put(video) once", MINT, True)
            + link("object store") + node("split", "Ray scheduler", "SPREAD across nodes")
            + link("one task per chunk") + fan(machines)
            + node("merge", "Coordinator merges", "segments returned as bytes"))
    return canvas(body, facts=(("server", "No shared disk"),
                               ("gauge", "ProgressBoard actor reports frames"),
                               ("retry", "Failed task is resubmitted")))


def modes() -> None:
    sequential, parallel, distributed = st.tabs(
        [":material/linear_scale: Sequential", ":material/memory: Parallel",
         ":material/hub: Distributed"], default=":material/memory: Parallel")
    sequential.html(sequential_diagram())
    parallel.html(parallel_diagram())
    distributed.html(distributed_diagram())


def ordering_and_recovery() -> None:
    with st.container(key="row_detail"):
        left, right = st.columns(2, gap="medium")
    with left, st.container(key="panel_order", height="stretch"):
        ui.panel_title("merge", "Chunks and frame order",
                       '<span class="sub">example: 600 frames, 4 workers</span>')
        st.html(lanes([(f"Worker {w}", [(f"chunk {w - 1}", 1), (f"chunk {w + 3}", 1)])
                       for w in range(1, 5)], PRIMARY))
        st.html(lanes([("Merge", [(str(i), 1) for i in range(8)])], MINT))
        st.html('<div class="sub">Chunks finish in any order; the merge waits for all, then '
                'joins by index. One file per chunk, so no locks.</div>')
    with right, st.container(key="panel_recovery", height="stretch"):
        ui.panel_title("retry", "Crash recovery", '<span class="sub">up to 2 retries</span>')
        st.html('<div class="stack">'
                + node("alert", "Failure detected", "closed pipe or Ray task error", PEACH, True)
                + link("retries left?")
                + fan([node("retry", "Re-queue chunk", "replace worker", PRIMARY, True),
                       node("alert", "Abort run", "delete partial file", PEACH)], join=False)
                + "</div>")
        st.html('<div class="sub">Try it: Process video → Parallel → Advanced → fault '
                'injection.</div>')


def comparison() -> None:
    with st.container(key="panel_compare"):
        ui.panel_title("layers", "Mode comparison")
        ui.table(["", "Sequential", "Parallel", "Distributed"], [
            ["Workers", "one process", "local processes", "Ray workers, one or many computers"],
            ["Scheduler", "simple loop", "coordinator over pipes", "Ray and coordinator"],
            ["Data movement", "none", "same file", "object store and network"],
            ["Overhead", "none", "start-up, seeking, merging", "serialisation, transfer"]])
    st.html('<div class="trio">' + "".join(
        f'<div class="formula" style="--c:{color}"><span>{name}</span><b>{formula}</b></div>'
        for name, formula, color in (
            ("Speedup", "S = T<sub>seq</sub> / T<sub>par</sub>", PRIMARY),
            ("Efficiency (p workers)", "E = S / p", MINT),
            ("Amdahl's Law (serial fraction f)", "S = 1 / (f + (1 − f) / p)", PEACH)))
        + "</div>")


def render() -> None:
    ui.page_header("Architecture", ("One pipeline, three ways to run it", "mint"))
    pipeline()
    modes()
    ordering_and_recovery()
    comparison()
