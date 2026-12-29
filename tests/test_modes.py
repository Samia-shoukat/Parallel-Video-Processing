"""End-to-end tests: real videos, real processes, real Ray workers."""
import numpy as np
import pytest

import config
from conftest import build_video, frame_numbers, numbered_frame
from execution import distributed
from execution.coordinator import (DISTRIBUTED, MODES, PARALLEL, SEQUENTIAL, RunConfig,
                                   run_job)
from execution.tracker import ExecutionError
from execution.worker_task import FaultSpec
from processing.filters import FilterSettings, apply_filters
from processing.video_loader import (prepare_video, probe_video, read_frames, run_ffmpeg,
                                     seek_is_exact)

SETTINGS = FilterSettings(operations=("grayscale",))


def run(info, tmp_path, mode, workers=2, settings=SETTINGS, **options):
    return run_job(info, settings, RunConfig(mode=mode, workers=workers, **options),
                   output_dir=tmp_path)


def decoded(path):
    return list(read_frames(str(path), 0))


def assert_no_temp_jobs():
    assert not list(config.TEMP_DIR.glob("job_*"))


def test_probe(video):
    info = probe_video(video)
    assert (info.width, info.height, info.frame_count) == (320, 240, 90)
    assert info.fps == pytest.approx(30) and info.has_audio
    assert not info.variable_frame_rate and info.duration == pytest.approx(3)


def test_seeking_is_frame_exact(video):
    whole = decoded(video)
    for start in (1, 13, 24, 25, 26, 47, 89):
        first = next(read_frames(str(video), start))
        assert np.array_equal(first, whole[start]), f"wrong frame after seeking to {start}"


@pytest.mark.parametrize("mode,workers", [(SEQUENTIAL, 1), (PARALLEL, 1), (PARALLEL, 3),
                                          (DISTRIBUTED, 1), (DISTRIBUTED, 3)])
def test_order_count_rate_audio_and_timing(video, tmp_path, mode, workers):
    updates = []
    result = run_job(probe_video(video), SETTINGS, RunConfig(mode=mode, workers=workers),
                     updates.append, output_dir=tmp_path)
    info = probe_video(result.output_path)
    assert frame_numbers(result.output_path) == list(range(90))
    assert (info.width, info.height, info.frame_count) == (320, 240, 90)
    assert info.fps == pytest.approx(30, abs=0.01)
    assert info.has_audio and result.audio_preserved
    assert result.total_time >= result.process_time + result.merge_time - 0.01 > 0
    assert result.throughput == pytest.approx(90 / result.total_time)
    assert updates[-1]["processed_frames"] == 90
    assert updates[-1]["completed_chunks"] == updates[-1]["total_chunks"] == result.chunks
    assert all(row["status"] == "done" for row in result.assignments)
    if mode != SEQUENTIAL:
        assert len({row["worker"] for row in result.assignments}) <= workers
    assert_no_temp_jobs()


def test_all_modes_give_identical_pixels_with_lossless_encoding(video, tmp_path):
    info = probe_video(video)
    settings = FilterSettings(operations=("resize", "brightness", "blur"), scale=0.5)
    outputs = [decoded(run(info, tmp_path, mode, 3, settings, crf=0).output_path)
               for mode in MODES]
    assert all(len(frames) == 90 for frames in outputs)
    for other in outputs[1:]:
        assert all(np.array_equal(a, b) for a, b in zip(outputs[0], other))


def test_output_matches_the_operation(video, tmp_path):
    settings = FilterSettings(operations=("edges",))
    result = run(probe_video(video), tmp_path, PARALLEL, settings=settings)
    expected = [apply_filters(f, settings) for f in decoded(video)]
    error = np.mean([np.abs(a.astype(int) - b).mean()
                     for a, b in zip(decoded(result.output_path), expected)])
    assert error < 3  # only lossy encoding separates them


@pytest.mark.parametrize("mode", [PARALLEL, DISTRIBUTED])
@pytest.mark.parametrize("kind", ["error", "crash"])
def test_failed_chunk_is_retried(video, tmp_path, mode, kind):
    result = run(probe_video(video), tmp_path, mode, fault=FaultSpec(1, kind))
    assert result.retries == 1
    attempts = [r for r in result.assignments if r["chunk"] == 1]
    assert [r["status"] for r in attempts] == ["failed", "done"]
    assert frame_numbers(result.output_path) == list(range(90))
    assert_no_temp_jobs()


@pytest.mark.parametrize("mode", [PARALLEL, DISTRIBUTED])
def test_gives_up_after_maximum_retries(video, tmp_path, mode):
    with pytest.raises(ExecutionError, match="failed 3 times"):
        run(probe_video(video), tmp_path, mode, fault=FaultSpec(1, "error", 99))
    assert not list(tmp_path.glob("*.mp4"))
    assert_no_temp_jobs()


@pytest.mark.parametrize("extension,codec", [("avi", "mpeg4"), ("avi", "mjpeg"), ("avi", "libx264"),
                                             ("mov", "libx264")])
def test_avi_and_mov_inputs(video, tmp_path, extension, codec):
    source = tmp_path / f"input.{extension}"
    assert run_ffmpeg(["-y", "-v", "error", "-i", str(video), "-c:v", codec, "-q:v", "3",
                       str(source)]).returncode == 0
    info = prepare_video(probe_video(source), tmp_path)
    assert info.frame_count == 90 and seek_is_exact(info)
    for workers in (2, 3):
        result = run(info, tmp_path / "out", PARALLEL, workers)
        assert frame_numbers(result.output_path) == list(range(90))


def test_odd_size_without_audio(tmp_path):
    source = tmp_path / "odd.avi"
    assert run_ffmpeg(["-y", "-v", "error", "-f", "lavfi", "-i",
                       "testsrc=size=161x121:rate=25:duration=2", "-c:v", "mpeg4",
                       str(source)]).returncode == 0
    result = run(prepare_video(probe_video(source), tmp_path), tmp_path / "out", PARALLEL)
    info = probe_video(result.output_path)
    assert info.frame_count == 50 and not info.has_audio
    assert info.width % 2 == 0 and info.height % 2 == 0


def test_variable_frame_rate_is_normalised(tmp_path, video):
    source = tmp_path / "vfr.mp4"
    assert run_ffmpeg(["-y", "-v", "error", "-i", str(video), "-vf",
                       "setpts='if(lt(N,45),N,45+(N-45)*2)/30/TB'", "-fps_mode", "vfr",
                       "-an", "-c:v", "libx264", str(source)]).returncode == 0
    info = probe_video(source)
    assert info.variable_frame_rate
    prepared = prepare_video(info, tmp_path)
    assert prepared.path != info.path and not prepared.variable_frame_rate
    assert not probe_video(prepared.path).variable_frame_rate


def test_longer_larger_video(tmp_path):
    source = build_video(tmp_path / "big.mp4", frames=200, width=640, height=480)
    result = run(probe_video(source), tmp_path / "out", PARALLEL, workers=4)
    assert frame_numbers(result.output_path) == list(range(200))
