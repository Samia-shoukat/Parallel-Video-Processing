"""Home page: headline numbers, upload, recent runs and a performance overview.
Everything shown comes from the run log and the saved benchmark reports."""
from html import escape
from pathlib import Path

import pandas as pd
import streamlit as st

from execution.coordinator import MODES, SEQUENTIAL
from ui import analytics, charts, components as ui, history, state
from ui.theme import COLORS
from ui.views.process import MODE_TITLES

RECENT = 5


def headline(entries: list) -> None:
    t = history.totals(entries)
    ui.metric_grid([
        {"label": "Videos processed", "icon": "play", "value": t["videos"],
         "note": f"{t['runs']} run{'' if t['runs'] == 1 else 's'}"},
        {"label": "Average speedup", "icon": "bolt",
         "value": "—" if t["speedup"] is None else f"{t['speedup']:.2f}",
         "unit": "" if t["speedup"] is None else "×",
         "note": "against sequential" if t["compared"] else "compare two modes"},
        {"label": "CPU usage", "icon": "cpu",
         "value": "—" if t["cpu"] is None else f"{t['cpu']:.0f}",
         "unit": "" if t["cpu"] is None else "%", "note": "average per run"},
        {"label": "Success rate", "icon": "check",
         "value": "—" if t["success"] is None else f"{t['success']:.0%}",
         "note": "completed runs"},
    ], layout="four")


def upload_card() -> None:
    session = st.session_state
    with st.container(key="hero"):
        left, right = st.columns([1, 1], vertical_alignment="center")
        with left:
            st.html(f'<div class="hero-title"><div class="bubble">{ui.icon("upload", 28)}</div>'
                    '<div><b>Upload your video</b><span class="sub">Drag and drop it, or browse your '
                    'computer</span></div></div>')
            if "info" in session:
                if st.button(f"Continue with {ui.shorten(session['video_name'], 28)}",
                             type="primary", icon=":material/arrow_forward:"):
                    st.switch_page(ui.PAGES["process"])
        with right:
            round_number = session.get("uploader_round", 0)
            upload = st.file_uploader("Choose a video", type=["mp4", "avi", "mov"],
                                      key=f"home_{round_number}", label_visibility="collapsed")
        if upload and session.get("upload_id") != upload.file_id:
            try:
                state.load_upload(upload)
            except state.ERRORS as error:
                state.clear_upload()
                st.error(str(error), icon=":material/error:")
            else:
                st.switch_page(ui.PAGES["process"])


@st.dialog("Processed video", width="large")
def show_run(entry: dict) -> None:
    output = Path(entry.get("output", ""))
    st.html(f'<div class="title">{escape(entry["video"])}</div><div class="sub">'
            f'{escape(entry["operations"])} · {MODE_TITLES[entry["mode"]]} · '
            f'{entry["seconds"]:.2f} s</div>')
    if not output.is_file():
        st.info("The output file is no longer on disk.", icon=":material/info:")
        return
    st.video(str(output))
    st.download_button("Download video", output.read_bytes(), output.name, "video/mp4",
                       type="primary", icon=":material/download:", on_click="ignore")


def recent_runs(entries: list) -> None:
    with st.container(key="panel_recent", height="stretch"):
        ui.panel_title("clock", "Recent projects", f'<span class="sub">last {RECENT} runs</span>')
        if not entries:
            st.html('<div class="sub">Processed videos will appear here.</div>')
        for number, entry in enumerate(entries[:RECENT]):
            done = entry["status"] == "completed"
            picture = (f'<img src="{entry["thumb"]}" alt="">' if entry.get("thumb")
                       else f'<span class="noimg">{ui.icon("film", 18)}</span>')
            status = ui.tag("Completed" if done else "Failed",
                            COLORS["success" if done else "danger"])
            seconds = f"{entry['seconds']:.1f} s" if done else "—"
            name = escape(entry["video"])
            with st.container(key=f"recent_{number}"):
                row, action = st.columns([6, 1])
                row.html(f'<div class="run">{picture}<div style="min-width:0">'
                         f'<b class="truncate" title="{name}">{name}</b>'
                         f'<small>{escape(entry.get("time", ""))} · {status}</small></div>'
                         f'{ui.mode_tag(entry["mode"])}<span class="time">{seconds}</span></div>')
                if action.button("View", key=f"view_{number}", disabled=not done,
                                 width="stretch"):
                    show_run(entry)


def comparison(entries: list):
    """(table of one configuration per mode, where it comes from) or (None, "")."""
    for path in analytics.saved_reports():
        try:
            report = analytics.load_report(path)
            table = report["table"]
            best = table.loc[table.groupby("mode")["time_s"].idxmin()]
            return (best.sort_values("mode", key=lambda m: m.map(MODES.index)),
                    f"Fastest per mode · benchmark of {report['video']['name']}")
        except (OSError, ValueError, KeyError):
            continue
    done = [e for e in entries if e["status"] == "completed"]
    if done:
        same = (done[0]["video"], done[0]["operations"])
        latest = {}
        for e in done:          # newest first, so the first one per mode wins
            if (e["video"], e["operations"]) == same:
                latest.setdefault(e["mode"], e)
        rows = [{"mode": m, "workers": latest[m]["workers"], "time_s": latest[m]["seconds"]}
                for m in MODES if m in latest]
        return pd.DataFrame(rows), f"Latest runs of {same[0]}"
    return None, ""


def overview(entries: list) -> None:
    with st.container(key="panel_overview", height="stretch"):
        ui.panel_title("chart", "Performance overview", '<span class="sub">seconds</span>')
        table, source = comparison(entries)
        if table is None:
            st.html(f'<div class="sub">Run a video in {MODE_TITLES[SEQUENTIAL]} and another mode '
                    'to compare them.</div>')
            return
        st.plotly_chart(charts.overview(table), width="stretch", config={"displayModeBar": False})
        st.html(f'<div class="sub truncate" title="{escape(source)}">{escape(source)}</div>')


def render() -> None:
    st.html('<div class="hello"><h1>Hello! 👋</h1><p>Process your videos with parallel and '
            'distributed computing.</p></div>')
    entries = history.load()
    headline(entries)
    upload_card()
    with st.container(key="row_home"):
        left, right = st.columns([3, 2], gap="medium")
    with left:
        recent_runs(entries)
    with right:
        overview(entries)
