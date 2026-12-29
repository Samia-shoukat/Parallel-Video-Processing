"""Test videos whose frames carry their own frame number as black/white blocks."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from execution import distributed                          # noqa: E402
from processing.video_loader import read_frames, run_ffmpeg  # noqa: E402
from processing.video_writer import FFmpegWriter           # noqa: E402

BITS = 8


def numbered_frame(number: int, width: int, height: int) -> np.ndarray:
    frame = np.full((height, width, 3), 90, np.uint8)
    block = width // BITS
    for bit in range(BITS):
        value = 255 if number >> bit & 1 else 0
        frame[: height // 2, bit * block:(bit + 1) * block] = value
    # a moving square so that consecutive frames are never identical
    x = (number * 3) % (width - 20)
    frame[height - 30:height - 10, x:x + 20] = (40, 200, 240)
    return frame


def frame_numbers(path) -> list:
    numbers = []
    for frame in read_frames(str(path), 0):
        height, width = frame.shape[:2]
        block = width // BITS
        row = frame[height // 4]
        numbers.append(sum(1 << bit for bit in range(BITS)
                           if row[bit * block + block // 2].mean() > 127))
    return numbers


def build_video(path, frames=90, width=320, height=240, fps=30, audio=True):
    """H.264 with B-frames and several key frames: the hard case for seeking."""
    silent = Path(path).with_name("silent_" + Path(path).stem + ".mp4")
    with FFmpegWriter(silent, width, height, fps, crf=12) as writer:
        for number in range(frames):
            writer.write(numbered_frame(number, width, height))
    args = ["-y", "-v", "error", "-i", str(silent)]
    if audio:
        args += ["-f", "lavfi", "-i", f"sine=duration={frames / fps}", "-c:a", "aac"]
    args += ["-c:v", "libx264", "-bf", "3", "-g", "25", "-crf", "12",
             "-pix_fmt", "yuv420p", str(path)]
    result = run_ffmpeg(args)
    assert result.returncode == 0, result.stderr
    silent.unlink()
    return Path(path)


@pytest.fixture(scope="session")
def video(tmp_path_factory):
    return build_video(tmp_path_factory.mktemp("videos") / "numbered.mp4")


@pytest.fixture(scope="session", autouse=True)
def stop_ray_at_end():
    yield
    distributed.shutdown()
