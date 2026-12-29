import cv2
import numpy as np
import pytest

from benchmarking import metrics
from benchmarking.comparison import plan_runs, summarise
from processing.filters import FilterSettings, apply_filters, output_size
from processing.frame_utils import make_chunks
from processing.video_loader import InvalidVideoError, probe_video
from utils.validation import validate_upload, validate_workers


@pytest.fixture
def image():
    return np.random.default_rng(1).integers(0, 256, (48, 64, 3), np.uint8)


def only(operation, **options):
    return FilterSettings(operations=(operation,), **options)


def test_grayscale(image):
    result = apply_filters(image, only("grayscale"))
    expected = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    assert all(np.array_equal(result[:, :, c], expected) for c in range(3))


def test_blur(image):
    result = apply_filters(image, only("blur", blur_kernel=7))
    assert np.array_equal(result, cv2.GaussianBlur(image, (7, 7), 0))


def test_edges(image):
    result = apply_filters(image, only("edges", canny_low=50, canny_high=100))
    expected = cv2.Canny(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), 50, 100)
    assert np.array_equal(result[:, :, 0], expected)


def test_brightness_saturates_instead_of_wrapping(image):
    brighter = apply_filters(image, only("brightness", brightness=100))
    darker = apply_filters(image, only("brightness", brightness=-100))
    assert np.array_equal(brighter, np.clip(image.astype(int) + 100, 0, 255))
    assert np.array_equal(darker, np.clip(image.astype(int) - 100, 0, 255))


def test_resize_and_even_dimensions(image):
    assert apply_filters(image, only("resize", scale=0.5)).shape == (24, 32, 3)
    assert output_size(101, 75, only("grayscale")) == (102, 76)
    assert apply_filters(image[:47, :63], only("grayscale")).shape == (48, 64, 3)


@pytest.mark.parametrize("bad", [
    {"operations": ()}, {"operations": ("sharpen",)}, {"blur_kernel": 4},
    {"scale": 0}, {"canny_low": 200, "canny_high": 100}])
def test_invalid_settings(bad):
    with pytest.raises(ValueError):
        FilterSettings(**bad)


@pytest.mark.parametrize("total,parts,minimum", [(100, 7, 1), (5, 16, 1), (95, 8, 10),
                                                 (1, 4, 10)])
def test_chunks_cover_every_frame_once_in_order(total, parts, minimum):
    chunks = make_chunks(total, parts, minimum)
    covered = [f for c in chunks for f in range(c.start, c.start + c.count)]
    assert covered == list(range(total))
    assert [c.index for c in chunks] == list(range(len(chunks)))
    assert [c.is_last for c in chunks].count(True) == 1 and chunks[-1].is_last
    assert max(c.count for c in chunks) - min(c.count for c in chunks) <= 1


def test_formulas():
    assert metrics.speedup(20, 5) == 4
    assert metrics.efficiency(3, 4) == 0.75
    assert metrics.amdahl_speedup(0.0, 8) == 8
    assert metrics.amdahl_speedup(0.5, 2) == pytest.approx(4 / 3)
    # Karp-Flatt is the inverse of Amdahl's Law
    assert metrics.karp_flatt(metrics.amdahl_speedup(0.2, 4), 4) == pytest.approx(0.2)
    assert metrics.karp_flatt(1.0, 1) is None
    with pytest.raises(ValueError):
        metrics.speedup(1, 0)


def test_summary_uses_median_and_sequential_baseline():
    def row(mode, workers, seconds):
        return {"mode": mode, "workers": workers, "total_time": seconds, "throughput": 1,
                "cpu_avg": 1, "memory_mb": 1, "startup_time": 0, "merge_time": 0}

    table = summarise([row("sequential", 1, t) for t in (9, 10, 30)]
                      + [row("parallel", 4, 4)])
    parallel = table[table["mode"] == "parallel"].iloc[0]
    assert parallel["speedup"] == 2.5 and parallel["efficiency"] == 0.625
    with pytest.raises(ValueError):
        summarise([row("parallel", 4, 4)])


def test_plan_runs_baseline_first_distributed_last():
    plan = plan_runs(("distributed", "parallel", "sequential"), [4, 2, 2])
    assert plan == [("sequential", 1), ("parallel", 2), ("parallel", 4),
                    ("distributed", 2), ("distributed", 4)]


def test_upload_validation():
    assert validate_upload("../../My Clip (1).MOV", 10) == "My_Clip_1.mov"
    for name, size in (("notes.txt", 10), ("clip.mp4", 0), ("clip.mp4", 10 ** 12)):
        with pytest.raises(InvalidVideoError):
            validate_upload(name, size)
    with pytest.raises(ValueError):
        validate_workers(0)


@pytest.mark.parametrize("content", [b"", b"this is not a video" * 100])
def test_corrupted_files_are_rejected(tmp_path, content):
    broken = tmp_path / "broken.mp4"
    broken.write_bytes(content)
    with pytest.raises(InvalidVideoError):
        probe_video(broken)


def test_truncated_video_is_rejected(tmp_path, video):
    broken = tmp_path / "cut.mp4"
    broken.write_bytes(video.read_bytes()[:2000])
    with pytest.raises(InvalidVideoError):
        probe_video(broken)
