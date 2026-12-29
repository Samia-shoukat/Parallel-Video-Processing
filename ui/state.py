"""Session state: the uploaded video and settings that survive page changes."""
import shutil
import uuid

import streamlit as st

import config
from execution.coordinator import MODES, SEQUENTIAL, RunConfig
from execution.tracker import ExecutionError
from execution.worker_task import FaultSpec
from processing.filters import FilterSettings
from processing.video_loader import InvalidVideoError, prepare_video, probe_video
from processing.video_writer import VideoWriteError, make_preview
from utils.validation import validate_upload

ERRORS = (InvalidVideoError, VideoWriteError, ExecutionError, ValueError, RuntimeError,
          ConnectionError, OSError)

DEFAULTS = {
    "cfg_ops": ["grayscale", "blur"], "cfg_scale": 0.5, "cfg_brightness": 30, "cfg_blur": 9,
    "cfg_canny": (80, 160), "cfg_mode": SEQUENTIAL, "cfg_workers": config.DEFAULT_WORKERS,
    "cfg_chunks": config.DEFAULT_CHUNKS_PER_WORKER, "cfg_address": config.RAY_ADDRESS,
    "cfg_fault": "none", "bench_modes": list(MODES), "bench_counts": [1, 2, 4],
    "bench_repeats": 1,
}
VIDEO_KEYS = ("upload_id", "folder", "original", "info", "preview", "video_name", "result",
              "result_settings", "snapshot", "run_error", "baselines")


def init() -> None:
    """Re-assigning each value stops Streamlit from discarding the state of
    widgets that are not on the current page."""
    for key, value in DEFAULTS.items():
        st.session_state[key] = st.session_state.get(key, value)


def settings():
    """The chosen FilterSettings, or None when no operation is selected."""
    state = st.session_state
    chosen = state["cfg_ops"]
    if not chosen:
        return None
    options = {}
    if "resize" in chosen:
        options["scale"] = state["cfg_scale"]
    if "brightness" in chosen:
        options["brightness"] = state["cfg_brightness"]
    if "blur" in chosen:
        options["blur_kernel"] = state["cfg_blur"]
    if "edges" in chosen:
        options["canny_low"], options["canny_high"] = state["cfg_canny"]
    return FilterSettings(operations=tuple(chosen), **options)


def run_config() -> RunConfig:
    state = st.session_state
    fault = (None if state["cfg_fault"] == "none"
             else FaultSpec(chunk_index=0, kind=state["cfg_fault"]))
    return RunConfig(mode=state["cfg_mode"], workers=state["cfg_workers"],
                     chunks_per_worker=state["cfg_chunks"],
                     ray_address=state["cfg_address"], fault=fault)


def load_upload(upload) -> None:
    """Save and validate a newly uploaded file (once per upload)."""
    state = st.session_state
    if state.get("upload_id") == upload.file_id:
        return
    clear_upload()
    folder = config.TEMP_DIR / f"session_{uuid.uuid4().hex[:8]}"
    folder.mkdir(parents=True)
    try:
        name = validate_upload(upload.name, upload.size)
        path = folder / name
        with open(path, "wb") as handle:
            shutil.copyfileobj(upload, handle)
        with st.spinner("Inspecting the video..."):
            original = probe_video(path)
            info = prepare_video(original, folder)
            preview = path
            if path.suffix != ".mp4" or original.codec.lower() not in ("h264", "avc1"):
                preview = folder / "preview.mp4"
                make_preview(path, preview)
    except ERRORS:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    state.update(upload_id=upload.file_id, folder=folder, original=original, info=info,
                 preview=preview, video_name=upload.name)


def clear_upload() -> None:
    state = st.session_state
    if state.get("folder"):
        shutil.rmtree(state["folder"], ignore_errors=True)
    for key in VIDEO_KEYS:
        state.pop(key, None)


def remove_video() -> None:
    """Button callback: forget the video and reset the upload widget."""
    clear_upload()
    st.session_state["uploader_round"] = st.session_state.get("uploader_round", 0) + 1
