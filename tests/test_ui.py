"""Dashboard tests: the real page functions, running real jobs."""
import pytest
from streamlit.testing.v1 import AppTest

import config
from execution.coordinator import RunConfig, run_job
from processing.filters import FilterSettings
from processing.video_loader import probe_video
from ui import analytics


def open_page(page: str, video=None, **session) -> AppTest:
    app = AppTest.from_file("ui_page.py", default_timeout=180)
    session["page"] = page
    if video:
        info = probe_video(video)
        session.update(info=info, original=info, preview=video, upload_id="test",
                       video_name=video.name)
    for key, value in session.items():
        app.session_state[key] = value
    app.run()
    assert not app.exception, app.exception
    return app


def start(app: AppTest, key: str) -> None:
    app.button(key=key).click().run()
    assert not app.exception, app.exception


@pytest.fixture(autouse=True)
def own_output_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "OUTPUT_DIR", tmp_path / "outputs")


@pytest.mark.parametrize("page", ["home", "process", "benchmark", "architecture"])
def test_pages_render_without_a_video(page):
    open_page(page)


def test_every_operation_has_its_parameter_control(video):
    app = open_page("process", video,
                    cfg_ops=["resize", "brightness", "grayscale", "blur", "edges"])
    labels = [s.label for s in app.slider]
    for label in ("Resize scale", "Brightness offset", "Blur kernel size", "Canny thresholds"):
        assert label in labels
    assert app.session_state["cfg_canny"] == (80, 160)


def test_operation_switches_edit_the_chosen_operations(video):
    app = open_page("process", video)
    app.toggle(key="op_edges").set_value(True).run()
    app.toggle(key="op_grayscale").set_value(False).run()
    assert app.session_state["cfg_ops"] == ["blur", "edges"]


def test_long_file_names_are_shortened():
    from ui import components
    short = components.shorten("WhatsApp_Video_2026-12-05_at_10_32_35_PM.mp4", 32)
    assert len(short) == 32 and short.startswith("WhatsApp") and short.endswith(".mp4")


def test_no_operation_disables_start(video):
    app = open_page("process", video, cfg_ops=[])
    assert app.button(key="start").disabled


def test_sequential_then_parallel_gives_measured_speedup(video):
    app = open_page("process", video)
    start(app, "start")
    first = app.session_state["result"]
    assert first.mode == "sequential" and first.frames == 90
    assert len(app.get("download_button")) == 1
    assert app.session_state["pending"] is False and not app.button(key="start").disabled

    app.radio(key="cfg_mode").set_value("parallel").run()
    assert app.selectbox(key="cfg_fault").value == "none"
    app.slider(key="cfg_workers").set_value(2).run()
    start(app, "start")
    second = app.session_state["result"]
    assert second.mode == "parallel" and second.workers == 2
    key = analytics.baseline_key("test", app.session_state["result_settings"])
    speedup = analytics.speedup_against(app.session_state["baselines"], key, second)
    assert speedup == pytest.approx(first.total_time / second.total_time)


def test_failed_run_shows_an_error_and_recovers(video, tmp_path):
    info = probe_video(video)
    gone = type(info)(**{**info.__dict__, "path": str(tmp_path / "missing.mp4")})
    app = open_page("process", video)
    app.session_state["info"] = gone
    start(app, "start")
    assert any("Processing failed" in e.value for e in app.error)
    assert app.session_state["pending"] is False and "result" not in app.session_state


def test_benchmark_runs_is_saved_and_can_be_reloaded(video):
    app = open_page("benchmark", video, bench_modes=["sequential", "parallel"],
                    bench_counts=[2])
    start(app, "run_benchmark")
    assert not app.error
    saved = analytics.saved_reports()
    assert len(saved) == 1
    report = analytics.load_report(saved[0])
    assert list(report["table"]["mode"]) == ["sequential", "parallel"]
    assert report["table"]["speedup"].iloc[0] == 1.0 and report["files"][0].exists()
    open_page("benchmark")  # history is readable with no video loaded


def test_worker_summary_uses_only_successful_attempts(video, tmp_path):
    result = run_job(probe_video(video), FilterSettings(), RunConfig(), output_dir=tmp_path)
    rows = result.assignments + [dict(result.assignments[0], status="failed")]
    summary = analytics.worker_summary(rows, result.process_time)
    assert summary["frames"].sum() == 90 and summary["chunks"].sum() == 1
    assert 0 < summary["busy_share"].iloc[0] <= 1
    assert analytics.speedup_against({}, "none", type("R", (), {"mode": "parallel"})) is None


def test_stylesheet_contains_no_markup():
    """Streamlit silently drops the whole style block if it contains '<tag'."""
    import re

    from ui import theme
    assert not re.search(r"<[A-Za-z/!]", theme._CSS)


def test_runs_are_logged_and_shown_on_the_home_page(video):
    from ui import history

    assert history.load() == []
    start(open_page("process", video), "start")
    history.record_failure("broken.mp4", "Grayscale Conversion", "parallel")
    failed, done = history.load()
    assert done["status"] == "completed" and done["thumb"].startswith("data:image/jpeg")
    assert history.totals(history.load())["success"] == 0.5
    home = open_page("home")
    assert [b.key for b in home.button] == ["view_0", "view_1"] and home.button[0].disabled
