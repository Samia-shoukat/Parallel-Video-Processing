"""Reading videos: probing metadata, validating input and decoding frame ranges."""
import hashlib
import re
import statistics
import subprocess
from dataclasses import dataclass, replace
from pathlib import Path

import cv2
import imageio_ffmpeg


class InvalidVideoError(ValueError):
    """The file is missing, corrupted or not a readable video."""


@dataclass(frozen=True)
class VideoInfo:
    path: str
    width: int
    height: int
    fps: float
    frame_count: int
    size_bytes: int
    codec: str
    has_audio: bool
    variable_frame_rate: bool

    @property
    def duration(self) -> float:
        return self.frame_count / self.fps


def ffmpeg_exe() -> str:
    """Path of the FFmpeg binary shipped with the imageio-ffmpeg package."""
    return imageio_ffmpeg.get_ffmpeg_exe()


def run_ffmpeg(args: list) -> subprocess.CompletedProcess:
    return subprocess.run([ffmpeg_exe(), "-hide_banner", *args], capture_output=True,
                          text=True, encoding="utf-8", errors="replace")


def open_capture(path: str) -> cv2.VideoCapture:
    """Open a video with a single decoder thread (one worker = one thread)."""
    capture = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    if not capture.isOpened():
        raise InvalidVideoError(f"OpenCV cannot open '{Path(path).name}'.")
    return capture


def _packet_timestamps(path: str) -> list:
    """Presentation timestamps of all video packets (demux only, no decoding)."""
    result = run_ffmpeg(["-v", "error", "-i", str(path), "-map", "0:v:0",
                         "-c", "copy", "-f", "framecrc", "-"])
    if result.returncode != 0:
        lines = result.stderr.strip().splitlines()
        raise InvalidVideoError("The video is corrupted or unsupported: "
                                + (lines[-1] if lines else "FFmpeg failed"))
    stamps = []
    for line in result.stdout.splitlines():
        if line and not line.startswith("#"):
            fields = line.split(",")
            stamps.append(int(fields[2]))
    return sorted(stamps)


def _is_variable_rate(stamps: list) -> bool:
    if len(stamps) < 3:
        return False
    gaps = [b - a for a, b in zip(stamps, stamps[1:])]
    typical = statistics.median(gaps)
    # Millisecond time bases alternate e.g. 33/34, so allow 10 % (at least 1 tick).
    tolerance = max(1, typical * 0.1)
    return any(abs(gap - typical) > tolerance for gap in gaps)


def probe_video(path) -> VideoInfo:
    """Validate a video file and collect its metadata."""
    path = Path(path)
    if not path.is_file() or path.stat().st_size == 0:
        raise InvalidVideoError("The file does not exist or is empty.")
    stamps = _packet_timestamps(str(path))
    if not stamps:
        raise InvalidVideoError("No video frames were found in the file.")

    capture = open_capture(str(path))
    try:
        ok, frame = capture.read()
        if not ok:
            raise InvalidVideoError("The first frame cannot be decoded (corrupted file?).")
        height, width = frame.shape[:2]
        fps = capture.get(cv2.CAP_PROP_FPS)
        fourcc = int(capture.get(cv2.CAP_PROP_FOURCC))
    finally:
        capture.release()
    if not 0 < fps <= 1000:
        raise InvalidVideoError("The video does not report a usable frame rate.")

    codec = "".join(chr((fourcc >> shift) & 0xFF) for shift in (0, 8, 16, 24)).strip("\x00 ")
    header = run_ffmpeg(["-i", str(path)]).stderr
    return VideoInfo(
        path=str(path), width=width, height=height, fps=fps, frame_count=len(stamps),
        size_bytes=path.stat().st_size, codec=codec or "unknown",
        has_audio=bool(re.search(r"Stream #\d+:\d+.*Audio:", header)),
        variable_frame_rate=_is_variable_rate(stamps),
    )


def seek_is_exact(info: VideoInfo, samples: int = 12) -> bool:
    """Check that jumping to a frame gives the same picture as playing up to it.

    Workers jump directly to the first frame of their chunk. For some files
    (several AVI variants) OpenCV lands one frame off while still reporting the
    requested position, so the pictures themselves have to be compared.
    """
    if info.frame_count < 3:
        return True
    step = max(1, info.frame_count // (samples + 1))
    wanted = set(range(step, info.frame_count, step))
    expected = {}
    for number, frame in enumerate(read_frames(info.path, 0)):
        if number in wanted:
            expected[number] = hashlib.md5(frame.tobytes()).digest()
    for number, digest in expected.items():
        try:
            frame = next(read_frames(info.path, number, 1), None)
        except InvalidVideoError:
            return False
        if frame is None or hashlib.md5(frame.tobytes()).digest() != digest:
            return False
    return True


def prepare_video(info: VideoInfo, work_dir) -> VideoInfo:
    """Return a video on which frame-accurate seeking is reliable.

    A file with a variable frame rate, or one that fails the seek check, is
    converted once to a regular H.264 file. This happens before any mode is
    timed, and all three modes then use the same prepared file.
    """
    if not info.variable_frame_rate and seek_is_exact(info):
        return info
    if info.variable_frame_rate:
        timing = f"fps={info.fps:.6f}"          # keep the duration (audio stays in sync)
    else:
        timing = f"setpts=N/({info.fps:.6f}*TB)"  # keep every frame, regular timestamps
    target = Path(work_dir) / f"{Path(info.path).stem}_prepared.mp4"
    result = run_ffmpeg([
        "-y", "-v", "error", "-i", info.path, "-map", "0:v:0", "-map", "0:a:0?",
        "-vf", f"{timing},pad=ceil(iw/2)*2:ceil(ih/2)*2", "-r", f"{info.fps:.6f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p",
        "-g", "30", "-c:a", "aac", str(target)])
    if result.returncode != 0:
        raise InvalidVideoError("Could not convert the video: "
                                + result.stderr.strip()[-300:])
    prepared = replace(probe_video(target), variable_frame_rate=False)
    if not seek_is_exact(prepared):
        raise InvalidVideoError("Frame-accurate seeking is not possible for this video.")
    return prepared


def read_frames(path: str, start: int, count: int = None):
    """Yield ``count`` frames beginning at frame ``start`` (None = until the end)."""
    capture = open_capture(path)
    try:
        if start:
            capture.set(cv2.CAP_PROP_POS_FRAMES, start)
            position = int(capture.get(cv2.CAP_PROP_POS_FRAMES))
            if position != start:
                raise InvalidVideoError(f"Seek failed: wanted frame {start}, got {position}.")
        produced = 0
        while count is None or produced < count:
            ok, frame = capture.read()
            if not ok:
                break
            yield frame
            produced += 1
    finally:
        capture.release()
