"""Reusable HTML building blocks. Every dynamic value is escaped."""
import base64
from html import escape

import streamlit as st

from ui.theme import COLORS, MODE_COLORS

PAGES = {}  # filled by the shell, used for links between pages

_ICON_PATHS = {
    "film": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 4v16M17 4v16M3 9h4M3 15h4M17 9h4M17 15h4"/>',
    "upload": '<path d="M12 16V4m0 0L7 9m5-5 5 5M4 17v2a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-2"/>',
    "sliders": '<path d="M4 7h10M18 7h2M4 17h2M10 17h10"/><circle cx="16" cy="7" r="2"/><circle cx="8" cy="17" r="2"/>',
    "cpu": '<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/>',
    "layers": '<path d="m12 3 9 5-9 5-9-5 9-5zM3 13l9 5 9-5"/>',
    "network": '<circle cx="12" cy="5" r="2.5"/><circle cx="5" cy="19" r="2.5"/><circle cx="19" cy="19" r="2.5"/><path d="M11 7.3 6.2 16.8M13 7.3l4.8 9.5M7.5 19h9"/>',
    "shield": '<path d="M12 3 5 6v6c0 4.5 3 7.5 7 9 4-1.5 7-4.5 7-9V6l-7-3zM9 12l2 2 4-4"/>',
    "chart": '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    "audio": '<path d="M4 10v4M8 6v12M12 3v18M16 8v8M20 11v2"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "play": '<path d="M7 5l12 7-12 7z"/>',
    "bolt": '<path d="M13 2 4 14h7l-1 8 9-12h-7l1-8z"/>',
    "gauge": '<path d="M4 18a9 9 0 1 1 16 0M12 14l4-5"/><circle cx="12" cy="15" r="1.5"/>',
    "users": '<circle cx="9" cy="8" r="3"/><path d="M3 20c0-3.5 2.5-6 6-6s6 2.5 6 6M16 5.5a3 3 0 0 1 0 5.5M18 14.5c2 .8 3 2.8 3 5.5"/>',
    "memory": '<rect x="3" y="7" width="18" height="10" rx="2"/><path d="M7 11v2M11 11v2M15 11v2M7 17v3M12 17v3M17 17v3"/>',
    "frame": '<path d="M4 9V5a1 1 0 0 1 1-1h4M15 4h4a1 1 0 0 1 1 1v4M20 15v4a1 1 0 0 1-1 1h-4M9 20H5a1 1 0 0 1-1-1v-4"/>',
    "file": '<path d="M6 3h8l4 4v14H6zM14 3v4h4"/>',
    "check": '<path d="m4 12 5 5L20 6"/>',
    "split": '<path d="M4 12h6M10 12l8-7M10 12l8 7M10 12h9"/>',
    "merge": '<path d="M4 5l8 7M4 19l8-7M4 12h16M17 9l3 3-3 3"/>',
    "server": '<rect x="4" y="4" width="16" height="7" rx="2"/><rect x="4" y="13" width="16" height="7" rx="2"/><path d="M8 7.5h.01M8 16.5h.01"/>',
    "box": '<path d="M12 3 4 7v10l8 4 8-4V7zM4 7l8 4 8-4M12 11v10"/>',
    "alert": '<path d="M12 4 2.5 20h19zM12 10v4M12 17h.01"/>',
    "retry": '<path d="M4 12a8 8 0 1 0 2.5-5.8L4 8.5M4 4v4.5h4.5"/>',
}


def icon(name: str, size: int = 18) -> str:
    """Icon drawn as a CSS mask so that it takes the text colour. (Inline <svg>
    is removed by Streamlit's HTML sanitiser.)"""
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
           'stroke="black" stroke-width="1.7" stroke-linecap="round" '
           f'stroke-linejoin="round">{_ICON_PATHS[name]}</svg>')
    url = "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()
    return (f'<span class="ico" aria-hidden="true" style="width:{size}px;height:{size}px;'
            f"-webkit-mask-image:url('{url}');mask-image:url('{url}')\"></span>")


def shorten(text: str, limit: int = 32) -> str:
    """Middle-truncate long names, keeping the start and the extension."""
    text = str(text)
    if len(text) <= limit:
        return text
    tail = limit // 3
    return f"{text[:limit - tail - 1]}…{text[-tail:]}"


def pill(text: str, tone: str = "success") -> str:
    return (f'<span class="pill" style="--c:{COLORS[tone]}"><span class="dot"></span>'
            f'{escape(text)}</span>')


def tag(text: str, color: str) -> str:
    return f'<span class="tag" style="--c:{color}">{escape(str(text))}</span>'


def mode_tag(mode: str) -> str:
    return tag(mode.title(), MODE_COLORS[mode])


def chip(icon_name: str, text: str) -> str:
    return (f'<span class="pill truncate" title="{escape(text)}">{icon(icon_name, 14)}'
            f'{escape(shorten(text, 34))}</span>')


def page_header(title: str, status: tuple, chips: str = "") -> None:
    st.html(f'<div class="topbar"><h1>{escape(title)}</h1>'
            f'<div class="chips">{chips}{pill(*status)}</div></div>')


def panel_title(icon_name: str, title: str, aside: str = "") -> None:
    """aside is ready-made HTML shown at the right edge."""
    st.html(f'<div class="panel-head"><div class="title">{icon(icon_name)}{escape(title)}</div>'
            f'{aside}</div>')


def legend_html(modes) -> str:
    return '<div class="legend">' + "".join(
        f'<span><i style="--c:{MODE_COLORS[m]}"></i>{m.title()}</span>' for m in modes) + "</div>"


def specs(items: list) -> None:
    """Compact property strip. items: (icon, label, value)."""
    st.html('<div class="specs">' + "".join(
        f'<div class="spec"><span>{icon(name, 13)}{escape(label)}</span><b>{escape(str(value))}</b></div>'
        for name, label, value in items) + "</div>")


def metric_grid(cards: list, min_width: int = 150, layout: str = "") -> None:
    """cards: dicts with label, value and optionally unit, note, accent, icon, meter (0-100).
    layout: "" (auto), "three" or "four" fixed columns."""
    cells = []
    for card in cards:
        unit = f'<small>{escape(card["unit"])}</small>' if card.get("unit") else ""
        note = f'<div class="note">{escape(card["note"])}</div>' if card.get("note") else ""
        mark = icon(card["icon"], 15) if card.get("icon") else ""
        meter = ""
        if card.get("meter") is not None:
            meter = f'<div class="meter"><i style="width:{min(100, card["meter"]):.0f}%"></i></div>'
        css = "metric accent" if card.get("accent") else "metric"
        cells.append(f'<div class="{css}"><div class="label">{mark}{escape(card["label"])}</div>'
                     f'<div class="value">{escape(str(card["value"]))}{unit}</div>{meter}{note}</div>')
    st.html(f'<div class="metrics {layout}" style="--min:{min_width}px">{"".join(cells)}</div>')


def task_map(assignments: list) -> None:
    """One row per worker; each block is one attempt, as wide as its measured time."""
    rows = {}
    for row in assignments:
        rows.setdefault(row["worker"], []).append(row)
    longest = max((sum(r["seconds"] or 0 for r in attempts) for attempts in rows.values()),
                  default=0) or 1
    lines = []
    for worker, attempts in rows.items():
        total = sum(r["seconds"] or 0 for r in attempts)
        blocks = "".join(
            f'<i style="width:{(r["seconds"] or 0) / longest * 100:.1f}%;'
            f'--c:{COLORS["danger"] if r["status"] == "failed" else COLORS["primary"]}" '
            f'title="Chunk {r["chunk"]}, attempt {r["attempt"]}: {r["status"]}">{r["chunk"]}</i>'
            for r in attempts)
        lines.append(f'<div class="taskrow"><div class="truncate" title="{escape(worker)}">'
                     f'{escape(worker.split(" / ")[-1])}</div><div class="track">{blocks}</div>'
                     f'<b>{total:.1f}s</b></div>')
    st.html(f'<div class="taskmap">{"".join(lines)}</div>')


def table(headers: list, rows: list, numeric: tuple = (), best: int = None) -> None:
    """Cells are ready-made HTML: escape text before passing it in."""
    def cell(tag_name, index, content):
        css = ' class="num"' if index in numeric else ""
        return f"<{tag_name}{css}>{content}</{tag_name}>"

    head = "".join(cell("th", i, escape(h)) for i, h in enumerate(headers))
    body = "".join(
        f'<tr{" class=" + chr(34) + "best" + chr(34) if n == best else ""}>'
        + "".join(cell("td", i, value) for i, value in enumerate(row)) + "</tr>"
        for n, row in enumerate(rows))
    st.html(f'<div class="table-wrap"><table class="data"><thead><tr>{head}</tr></thead>'
            f'<tbody>{body}</tbody></table></div>')


def empty_state(icon_name: str, title: str, text: str) -> None:
    st.html(f'<div class="empty">{icon(icon_name, 34)}<h3>{escape(title)}</h3>'
            f'<p>{escape(text)}</p></div>')


def page_link(name: str, label: str, icon_name: str) -> None:
    if name in PAGES:
        st.page_link(PAGES[name], label=label, icon=icon_name)


def live_html(snapshot: dict, prefix: str = "") -> str:
    """Progress card built from a coordinator snapshot (real values only)."""
    total, done = snapshot["total_chunks"], snapshot["completed_chunks"]
    running = min(snapshot["active_workers"], total - done)
    fraction = min(1.0, snapshot["processed_frames"] / snapshot["total_frames"])
    status = snapshot["status"]
    stage = (3 if status == "Completed" else 2 if status.startswith("Merging")
             else 0 if status.startswith(("Starting", "Sending")) else 1)
    stages = "".join(
        f'<span class="{"past" if i < stage or stage == 3 else "on" if i == stage else ""}">{name}</span>'
        for i, name in enumerate(("Prepare", "Process", "Merge", "Done")))
    cells = "".join(f'<i class="{"done" if i < done else "run" if i < done + running else ""}"></i>'
                    for i in range(total))
    retries = (" " + tag(f"{snapshot['retries']} retry(ies)", COLORS["warning"])
               if snapshot["retries"] else "")
    values = (("Tasks", f"{done} / {total}"),
              ("Frames", f"{snapshot['processed_frames']:,} / {snapshot['total_frames']:,}"),
              ("Active workers", str(snapshot["active_workers"])),
              ("Elapsed", f"{snapshot['elapsed']:.1f} s"))
    stats = "".join(f"<div>{label}<b>{value}</b></div>" for label, value in values)
    return (f'<div class="live"><div class="ring" style="--p:{fraction * 100:.1f}"><b>{fraction:.0%}</b></div>'
            f'<div><b>{escape(prefix + status)}</b>{retries}<div class="stages">{stages}</div>'
            f'<div class="chunks" title="Tasks: completed, running, waiting">{cells}</div></div>'
            f'<div class="stats">{stats}</div></div>')
