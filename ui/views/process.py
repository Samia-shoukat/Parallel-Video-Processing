"""Page 1: upload, configure, run and inspect one processing job."""
from html import escape
from pathlib import Path

import streamlit as st

import config
from execution import distributed
from execution.coordinator import DISTRIBUTED, MODES, PARALLEL, SEQUENTIAL, run_job
from processing.filters import LABELS, OPERATIONS
from ui import analytics, charts, components as ui, history, state, theme
from ui.theme import COLORS

MODE_TITLES = {SEQUENTIAL: "Sequential", PARALLEL: "Parallel", DISTRIBUTED: "Distributed"}
MODE_ICONS = {SEQUENTIAL: ":material/linear_scale:", PARALLEL: ":material/memory:",
              DISTRIBUTED: ":material/hub:"}
MODE_HINTS = {SEQUENTIAL: "One process · the baseline",
              PARALLEL: "Multiprocessing on this computer",
              DISTRIBUTED: "Ray tasks on one or more machines"}


def count(number: int, word: str, plural: str = "") -> str:
    return f"{number} {word if number == 1 else plural or word + 's'}"


def upload_area() -> None:
    round_number = st.session_state.get("uploader_round", 0)
    upload = st.file_uploader("Drop a video to start", type=["mp4", "avi", "mov"],
                              key=f"uploader_{round_number}", label_visibility="collapsed")
    if upload:
        try:
            state.load_upload(upload)
        except state.ERRORS as error:
            state.clear_upload()
            st.error(str(error), icon=":material/error:")
        else:
            st.rerun()


def preview_panel() -> None:
    session = st.session_state
    info, original = session["info"], session["original"]
    result = session.get("result")
    output = Path(result.output_path) if result else None
    with st.container(key="panel_preview"):
        if output and output.exists():
            before, after, both = st.tabs(["Original", "Processed", "Compare"],
                                          default="Processed")
            before.video(str(session["preview"]))
            after.video(str(output))
            left, right = both.columns(2)
            left.video(str(session["preview"]))
            right.video(str(output))
        else:
            st.video(str(session["preview"]))
        with st.container(horizontal=True, vertical_alignment="center",
                          horizontal_alignment="distribute"):
            name = session["video_name"]
            st.html(f'<div class="title truncate" title="{escape(name)}">'
                    f'{escape(ui.shorten(name, 34))}</div>', width="content")
            st.button("Remove", icon=":material/delete:", on_click=state.remove_video,
                      disabled=session.get("pending", False), type="tertiary")
        ui.specs([
            ("frame", "Resolution", f"{original.width}×{original.height}"),
            ("clock", "Duration", f"{original.duration:.1f} s"),
            ("gauge", "Frame rate", f"{original.fps:.2f} FPS"),
            ("layers", "Frames", f"{original.frame_count:,}"),
            ("file", "Size", f"{original.size_bytes / 1024 / 1024:.1f} MB"),
            ("film", "Codec", original.codec),
            ("audio", "Audio", "Yes" if original.has_audio else "No"),
        ])
    if info.path != original.path:
        reason = ("variable frame rate" if original.variable_frame_rate
                  else "no exact seeking")
        st.info(f"Converted once to H.264 ({reason}); all modes use that file.",
                icon=":material/info:")


def _sync_operations() -> None:
    """cfg_ops stays the single source of truth; the switches only edit it."""
    st.session_state["cfg_ops"] = [op for op in OPERATIONS if st.session_state.get(f"op_{op}")]


def _parameter(operation: str) -> None:
    if operation == "resize":
        st.slider("Resize scale", 0.1, 2.0, step=0.05, key="cfg_scale")
    elif operation == "brightness":
        st.slider("Brightness offset", -100, 100, step=5, key="cfg_brightness")
    elif operation == "blur":
        st.slider("Blur kernel size", 3, 31, step=2, key="cfg_blur")
    elif operation == "edges":
        st.slider("Canny thresholds", 0, 500, step=10, key="cfg_canny")


def operations_panel() -> None:
    session = st.session_state
    with st.container(key="panel_operations", gap="xsmall"):
        ui.panel_title("sliders", "Operations",
                       f'<span class="sub">{len(session["cfg_ops"])} on</span>')
        for operation in OPERATIONS:
            session[f"op_{operation}"] = operation in session["cfg_ops"]
            with st.container(key=f"oprow_{operation}"):
                st.toggle(LABELS[operation], key=f"op_{operation}", on_change=_sync_operations)
                if session[f"op_{operation}"]:
                    _parameter(operation)
        if not session["cfg_ops"]:
            st.warning("Switch on at least one operation.", icon=":material/warning:")


def run_panel() -> None:
    """Execution mode, workers and the start button."""
    session = st.session_state
    with st.container(key="panel_run"):
        ui.panel_title("bolt", "Execution")
        st.radio("Processing mode", MODES, key="cfg_mode", horizontal=True,
                 format_func=lambda m: f"{MODE_ICONS[m]} {MODE_TITLES[m]}",
                 label_visibility="collapsed")
        mode = session["cfg_mode"]
        st.html(f'<div class="sub">{MODE_HINTS[mode]}</div>')
        if mode != SEQUENTIAL:
            st.slider("Number of workers", 1, config.MAX_WORKERS, key="cfg_workers",
                      help=f"This computer has {config.LOGICAL_CORES} logical CPUs.")
            st.slider("Chunks per worker", 1, 8, key="cfg_chunks",
                      help="More chunks balance the load better but add overhead.")
            with st.expander("Advanced", icon=":material/tune:"):
                if mode == DISTRIBUTED:
                    st.text_input("Ray cluster address", key="cfg_address",
                                  placeholder="empty = this computer only")
                st.selectbox("Fault injection (demo)", ["none", "error", "crash"], key="cfg_fault",
                             help="One chunk fails on its first attempt so that you can watch "
                                  "the retry.")
        settings = state.settings()
        pending = session.get("pending", False)
        st.button("Processing…" if pending else "Start Processing", type="primary",
                  icon=":material/hourglass_top:" if pending else ":material/play_arrow:",
                  width="stretch", on_click=_request_start, key="start",
                  disabled=pending or settings is None or "info" not in session)


def _request_start() -> None:
    st.session_state["pending"] = True
    for key in ("result", "run_error", "snapshot"):
        st.session_state.pop(key, None)


def run_pending(settings) -> None:
    """Run the job requested by the button, streaming progress into one card."""
    session = st.session_state
    theme.hide_stale()
    panel = st.empty()
    panel.info("Starting… keep this page open while the job runs.", icon=":material/hourglass_top:")

    def update(snapshot):
        session["snapshot"] = snapshot
        panel.html(ui.live_html(snapshot))

    try:
        result = run_job(session["info"], settings, state.run_config(), update)
        key = analytics.baseline_key(session["upload_id"], settings)
        if result.mode == SEQUENTIAL:
            session.setdefault("baselines", {})[key] = result.total_time
        session.update(result=result, result_settings=settings)
        history.record_result(session["video_name"], settings.describe(), result,
                              analytics.speedup_against(session.get("baselines"), key, result))
    except state.ERRORS as error:
        session["run_error"] = str(error)
        history.record_failure(session["video_name"], settings.describe(), session["cfg_mode"])
    finally:
        session["pending"] = False
    st.rerun()  # redraw with the button enabled again


def results_summary() -> None:
    """Headline figures and the download, shown under the preview."""
    session = st.session_state
    result, settings = session["result"], session["result_settings"]
    speedup = analytics.speedup_against(
        session.get("baselines"), analytics.baseline_key(session["upload_id"], settings), result)
    for warning in result.warnings:
        st.warning(warning, icon=":material/warning:")
    if speedup is None:
        note = "run Sequential to compare"
    elif result.mode == SEQUENTIAL:
        note = "baseline"
    else:
        note = "vs sequential" + (" · incl. retry" if result.retries else "")

    output = Path(result.output_path)
    with st.container(horizontal=True, vertical_alignment="center",
                      horizontal_alignment="distribute"):
        st.html(f'<div class="topbar"><div class="chips">{ui.pill("Completed")}'
                f'{ui.mode_tag(result.mode)}<span class="sub">{count(result.chunks, "task")} · '
                f'{result.frames:,} frames · {count(result.retries, "retry", "retries")}'
                '</span></div></div>',
                width="content")
        if output.exists():
            st.download_button("Download video", output.read_bytes(), output.name, "video/mp4",
                               type="primary", icon=":material/download:", on_click="ignore")
        else:
            st.caption("The output file is no longer on disk.")
    ui.metric_grid([
        {"label": "Execution time", "icon": "clock", "value": f"{result.total_time:.2f}",
         "unit": "s", "accent": True},
        {"label": "Speed", "icon": "gauge", "value": f"{result.throughput:.1f}", "unit": "FPS"},
        {"label": "Speedup", "icon": "bolt", "value": "—" if speedup is None else f"{speedup:.2f}",
         "unit": "" if speedup is None else "×", "note": note},
        {"label": "Workers", "icon": "users", "value": result.workers,
         "note": count(result.chunks, "chunk")},
        {"label": "CPU", "icon": "cpu", "value": f"{result.cpu_avg:.0f}", "unit": "%",
         "meter": result.cpu_avg, "note": f"peak {result.cpu_peak:.0f}%"},
        {"label": "Peak memory", "icon": "memory", "value": f"{result.memory_mb:.0f}",
         "unit": "MB"},
    ], layout="three")
    if result.retries:
        failed = [r for r in result.assignments if r["status"] == "failed"]
        st.warning(" · ".join(f"Retried chunk {r['chunk']} (attempt {r['attempt']}): {r['error']}"
                              for r in failed), icon=":material/replay:")


def task_panels(result) -> None:
    """Under the results: who did which task, and how busy each worker was."""
    with st.container(key="panel_taskmap"):
        ui.panel_title("split", "Task distribution",
                       '<span class="sub">width = seconds</span>')
        ui.task_map(result.assignments)
    with st.container(key="panel_workers"):
        workers_view(result)


def time_panel(result) -> None:
    with st.container(key="panel_time"):
        ui.panel_title("clock", "Time breakdown")
        st.plotly_chart(charts.phase_breakdown(result.process_time, result.merge_time),
                        width="stretch", config={"displayModeBar": False})
        rows = [("Processing phase", f"{result.process_time:.2f} s"),
                ("Merge and audio", f"{result.merge_time:.2f} s")]
        if result.mode == PARALLEL:
            rows.append(("Worker start-up (included)", f"{result.startup_time:.2f} s"))
        elif result.mode == DISTRIBUTED:
            rows.append(("Ray start-up (excluded)", f"{result.startup_time:.2f} s"))
        rows += [("Frames written", f"{result.frames:,}"),
                 ("Audio kept", "Yes" if result.audio_preserved else "No")]
        st.html("".join(f'<div class="kv"><span>{k}</span><span>{v}</span></div>'
                        for k, v in rows))


def workers_view(result) -> None:
    summary = analytics.worker_summary(result.assignments, result.process_time)
    names = [":material/bar_chart: Utilisation", ":material/list_alt: Task log"]
    cluster = result.mode == DISTRIBUTED and distributed.ray.is_initialized()
    if cluster:
        names.append(":material/dns: Cluster")
    tabs = st.tabs(names)
    with tabs[0]:
            st.plotly_chart(charts.worker_utilisation(summary), width="stretch",
                            config={"displayModeBar": False})
            ui.table(["Worker", "Chunks", "Frames", "Busy time", "Busy share"],
                     [[escape(r.worker), r.chunks, f"{r.frames:,}", f"{r.busy_seconds:.2f} s",
                       f"{r.busy_share:.0%}"] for r in summary.itertuples()],
                     numeric=(1, 2, 3, 4))
    with tabs[1]:
        tones = {"done": COLORS["success"], "failed": COLORS["danger"],
                 "running": COLORS["warning"]}
        ui.table(["Chunk", "First frame", "Frames", "Attempt", "Worker", "Status", "Seconds",
                  "Error"],
                 [[r["chunk"], f"{r['first_frame']:,}", f"{r['frames']:,}", r["attempt"],
                   escape(r["worker"]), ui.tag(r["status"], tones[r["status"]]),
                   "—" if r["seconds"] is None else f"{r['seconds']:.2f}",
                   escape(r["error"]) or "—"] for r in result.assignments],
                 numeric=(0, 1, 2, 3, 6))
    if cluster:
        with tabs[2]:
            ui.table(["Node", "IP address", "CPUs", "Role"],
                     [[escape(n["node"]), escape(n["ip"]), f"{n['cpus']:.0f}",
                       "Head" if n["head"] else "Worker"] for n in distributed.cluster_nodes()],
                     numeric=(2,))


def render() -> None:
    session = st.session_state
    loaded = "info" in session
    status = (("Processing", "warning") if session.get("pending")
              else ("Ready", "success") if loaded else ("Waiting for a video", "mint"))
    ui.page_header("Process video", status,
                   ui.chip("film", session["video_name"]) if loaded else "")
    with st.container(key="row_workspace"):
        stage, controls = st.columns([13, 7], gap="medium")
    with stage:
        if loaded:
            preview_panel()
        else:
            upload_area()
        activity = st.container()
    with controls:
        operations_panel()
        run_panel()

    settings = state.settings()
    with activity:
        if loaded and session.get("pending") and settings:
            run_pending(settings)
        elif "run_error" in session:
            st.error(f"Processing failed: {session['run_error']}", icon=":material/error:")
        elif "result" in session:
            with st.container(key="results_area_summary"):
                results_summary()
    session["pending"] = False
    # Each column grows on its own, so neither leaves a hole beside the other.
    if "result" in session:
        with stage, st.container(key="results_area_tasks"):
            task_panels(session["result"])
        with controls, st.container(key="results_area_time"):
            time_panel(session["result"])
