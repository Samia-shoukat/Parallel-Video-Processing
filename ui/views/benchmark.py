"""Page 2: run the same job in every mode and compare the measurements."""
from html import escape

import pandas as pd
import streamlit as st

import config
from benchmarking.comparison import run_benchmark, save_report
from execution.coordinator import MODES, SEQUENTIAL, RunConfig
from ui import analytics, charts, components as ui, state, theme
from ui.theme import COLORS, MODE_COLORS
from ui.views.process import MODE_TITLES


def _request_run() -> None:
    st.session_state["bench_pending"] = True
    st.session_state.pop("bench_error", None)


def setup(settings) -> None:
    session = st.session_state
    pending = session.get("bench_pending", False)
    with st.container(key="panel_bench"):
        with st.container(key="row_bench"):
            first, second, third, fourth = st.columns([4, 3, 2, 2], vertical_alignment="bottom")
        first.multiselect("Modes", MODES, key="bench_modes", format_func=MODE_TITLES.get,
                          help="Sequential always runs first as the baseline.")
        second.multiselect("Worker counts", list(range(1, config.MAX_WORKERS + 1)),
                           key="bench_counts")
        third.number_input("Trials", 1, 5, key="bench_repeats", help="The median time is used.")
        ready = bool(session["bench_modes"] and session["bench_counts"] and settings)
        fourth.button("Running…" if pending else "Run benchmark", type="primary",
                      icon=":material/hourglass_top:" if pending else ":material/play_arrow:",
                      on_click=_request_run, disabled=pending or not ready, key="run_benchmark",
                      width="stretch")
        summary = settings.describe() if settings else "No operation selected"
        with st.container(horizontal=True, vertical_alignment="center"):
            st.html(f'<div class="sub">Operations: {escape(summary)}</div>', width="content")
            ui.page_link("process", "Change", ":material/edit:")


def run_pending(settings) -> None:
    session = st.session_state
    theme.hide_stale()
    overall, panel = st.progress(0.0, "Starting… keep this page open"), st.empty()

    def update(finished, total, label, snapshot):
        overall.progress(finished / total, f"Run {finished + 1} of {total}: {label}")
        panel.html(ui.live_html(snapshot))

    try:
        report = run_benchmark(session["info"], settings, tuple(session["bench_modes"]),
                               session["bench_counts"], int(session["bench_repeats"]),
                               session["cfg_address"],
                               RunConfig(chunks_per_worker=session["cfg_chunks"]),
                               on_progress=update)
        _csv_path, json_path = save_report(report)
        session["report_choice"] = json_path
    except state.ERRORS as error:
        session["bench_error"] = str(error)
    finally:
        session["bench_pending"] = False
    st.rerun()


def highlights(report: dict) -> None:
    table = report["table"]
    fastest = table.loc[table["time_s"].idxmin()]
    others = table[table["mode"] != SEQUENTIAL]
    baseline = table[table["mode"] == SEQUENTIAL].iloc[0]
    cards = [{"label": "Fastest", "icon": "bolt", "accent": True,
              "value": analytics.configuration_label(fastest["mode"], fastest["workers"]),
              "note": f"{fastest['time_s']:.2f} s · {fastest['throughput_fps']:.1f} frames/s"},
             {"label": "Sequential baseline", "icon": "clock",
              "value": f"{baseline['time_s']:.2f}", "unit": "s",
              "note": f"{baseline['throughput_fps']:.1f} frames/s"}]
    if len(others):
        best = others.loc[others["speedup"].idxmax()]
        cards.append({"label": "Best speedup", "icon": "gauge",
                      "value": f"{best['speedup']:.2f}", "unit": "×",
                      "note": analytics.configuration_label(best["mode"], best["workers"])})
        cards.append({"label": "Parallel efficiency", "icon": "users",
                      "value": f"{best['efficiency']:.0%}", "meter": best["efficiency"] * 100,
                      "note": "best speedup ÷ workers"})
    ui.metric_grid(cards, layout="four")
    if len(others) and others["speedup"].max() <= 1:
        st.warning("Nothing beat sequential here: for short videos, start-up costs more than "
                   "it saves.", icon=":material/info:")
    if len(others) and others["efficiency"].max() > 1.15:
        st.warning("Efficiency well above 100%: the baseline was probably slowed by other "
                   "programs. Repeat with 3 or more trials.", icon=":material/warning:")


def comparison_table(table: pd.DataFrame) -> None:
    def number(value, pattern):
        return "—" if pd.isna(value) else pattern.format(value)

    rows = []
    for r in table.to_dict("records"):
        row = [ui.tag(r["mode"].title(), MODE_COLORS[r["mode"]]), r["workers"],
               number(r["time_s"], "{:.2f}"), number(r["speedup"], "{:.2f}"),
               number(r["efficiency"], "{:.2f}"), number(r["serial_fraction"], "{:.2f}"),
               number(r["throughput_fps"], "{:.1f}"), number(r["cpu_avg_pct"], "{:.0f}"),
               number(r["memory_mb"], "{:.0f}"), number(r["startup_s"], "{:.2f}"),
               number(r["merge_s"], "{:.2f}")]
        if "frames_match" in r:
            psnr = r["min_psnr_db"]
            row.append(ui.tag("match", COLORS["success"]) if r["frames_match"]
                       else ui.tag("differ", COLORS["danger"]))
            row.append("identical" if pd.isna(psnr) or psnr == float("inf") else f"{psnr:.1f}")
        rows.append(row)
    headers = ["Mode", "Workers", "Time (s)", "Speedup", "Efficiency", "Serial e",
               "Frames/s", "CPU %", "Memory MB", "Start-up (s)", "Merge (s)"]
    if "frames_match" in table:
        headers += ["Frames", "PSNR (dB)"]
    ui.table(headers, rows, numeric=tuple(range(1, 11)) + (12,),
             best=int(table["time_s"].values.argmin()))


def card(key: str, icon_name: str, title: str, aside: str, figure) -> None:
    with st.container(key=f"panel_{key}", height="stretch"):
        ui.panel_title(icon_name, title, aside)
        st.plotly_chart(figure, width="stretch", config={"displayModeBar": False})


def hint(text: str) -> str:
    return f'<span class="sub">{text}</span>'


def show_report(report: dict) -> None:
    table, video, machine = report["table"], report["video"], report["machine"]
    st.html('<div class="topbar"><div class="chips">'
            + ui.chip("frame", f"{video['width']}×{video['height']} · {video['frames']} frames")
            + ui.chip("cpu", f"{machine['physical_cores']} cores / {machine['logical_cores']} threads")
            + ui.chip("retry", f"median of {report['repeats']}")
            + ui.chip("network", f"Ray: {report.get('ray_cluster', 'local')}")
            + "</div>" + ui.legend_html(dict.fromkeys(table["mode"])) + "</div>")
    highlights(report)

    with st.container(key="row_time"):
        left, right = st.columns(2, gap="medium")
    with left:
        card("time", "clock", "Execution time", hint("seconds · lower is better"),
             charts.execution_time(table))
    with right:
        card("speedup", "bolt", "Speedup", hint("above 1 is faster"), charts.speedup(table))
    with st.container(key="row_resources"):
        first, second, third = st.columns(3, gap="medium")
    with first:
        card("fps", "gauge", "Processing speed", hint("frames/s"), charts.throughput(table))
    with second:
        card("cpu", "cpu", "CPU", hint("% of all cores"), charts.cpu_utilisation(table))
    with third:
        card("memory", "memory", "Peak memory", hint("MB"), charts.memory_usage(table))
    with st.container(key="row_scaling"):
        left, right = st.columns(2, gap="medium")
    with left:
        card("scale_speed", "users", "Worker scaling", hint("speedup"),
             charts.speedup_scaling(table))
    with right:
        card("scale_eff", "users", "Scaling efficiency", hint("speedup ÷ workers"),
             charts.efficiency_scaling(table))

    with st.container(key="panel_data"):
        ui.panel_title("layers", "Benchmark data",
                       '<span class="sub" title="Serial e: Karp-Flatt serial fraction. PSNR '
                       'compares each output with the sequential one.">Serial e · PSNR ⓘ</span>')
        comparison_table(table)


def exports(reports: list, report: dict, choice) -> None:
    with st.container(key="panel_reports"):
        ui.panel_title("file", "Saved reports", f'<span class="sub">{len(reports)} on disk</span>')
        rows = []
        for path in reports[:6]:
            saved = analytics.load_summary(path)
            name = escape(saved["video"])
            rows.append([escape(saved["created"]),
                         f'<span title="{name}">{escape(ui.shorten(saved["video"], 30))}</span>',
                         escape(saved["operations"]),
                         ui.tag("Shown", COLORS["success"]) if path == choice else ""])
        ui.table(["Measured", "Video", "Operations", ""], rows)
        with st.container(horizontal=True):
            for label, path, mime in (("Export CSV", report["files"][0], "text/csv"),
                                      ("Export JSON", report["files"][1], "application/json")):
                if path.exists():
                    st.download_button(label, path.read_bytes(), path.name, mime,
                                       icon=":material/download:", on_click="ignore")


def history() -> None:
    reports = analytics.saved_reports()
    if not reports:
        ui.empty_state("chart", "No benchmark yet", "Run one to see the analytics here.")
        return
    if st.session_state.get("report_choice") not in reports:
        st.session_state["report_choice"] = reports[0]
    choice = st.selectbox("Report shown", reports, key="report_choice",
                          format_func=analytics.report_title, label_visibility="collapsed")
    try:
        report = analytics.load_report(choice)
        show_report(report)
    except (OSError, ValueError, KeyError) as error:
        st.error(f"This report cannot be read: {error}", icon=":material/error:")
        return
    exports(reports, report, choice)


def render() -> None:
    session = st.session_state
    loaded = "info" in session
    status = (("Benchmark running", "warning") if session.get("bench_pending")
              else ("Ready", "success") if loaded else ("No video loaded", "mint"))
    ui.page_header("Benchmark", status,
                   ui.chip("film", session["video_name"]) if loaded else "")
    settings = state.settings()
    if loaded:
        setup(settings)
        if session.get("bench_pending") and settings:
            run_pending(settings)
        if "bench_error" in session:
            st.error(f"Benchmark failed: {session['bench_error']}", icon=":material/error:")
    else:
        with st.container(horizontal=True, vertical_alignment="center"):
            st.html('<div class="sub">Upload a video to run a new benchmark. Saved reports are '
                    'below.</div>', width="content")
            ui.page_link("process", "Upload", ":material/upload:")
    session["bench_pending"] = False
    with st.container(key="results_area"):
        history()
