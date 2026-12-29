"""Writing videos with FFmpeg: encoding segments, merging them and adding audio."""
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from processing.video_loader import ffmpeg_exe, run_ffmpeg


class VideoWriteError(RuntimeError):
    pass


class FFmpegWriter:
    """Streams raw BGR frames into one FFmpeg/H.264 encoder process.

    Each worker owns its own writer and its own file, so two workers never
    write to the same file and no file lock is needed.
    """

    def __init__(self, path, width: int, height: int, fps: float,
                 preset: str = "veryfast", crf: int = 20):
        self.path = str(path)
        self.shape = (height, width, 3)
        self.frames = 0
        self._log = tempfile.TemporaryFile()  # a file cannot fill up and block like a pipe
        command = [
            ffmpeg_exe(), "-hide_banner", "-v", "error", "-y",
            "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{width}x{height}",
            "-r", f"{fps:.6f}", "-i", "-",
            "-an", "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
            "-threads", "1", "-bf", "0", "-pix_fmt", "yuv420p", self.path,
        ]
        self._process = subprocess.Popen(command, stdin=subprocess.PIPE,
                                         stdout=subprocess.DEVNULL, stderr=self._log)

    def write(self, frame: np.ndarray) -> None:
        if frame.shape != self.shape:
            raise VideoWriteError(f"Frame shape {frame.shape} does not match {self.shape}.")
        try:
            self._process.stdin.write(frame.tobytes())
        except OSError as error:
            raise VideoWriteError(f"FFmpeg stopped early: {self._read_log()}") from error
        self.frames += 1

    def _read_log(self) -> str:
        self._log.seek(0)
        return self._log.read().decode("utf-8", "replace").strip()[-500:]

    def close(self) -> None:
        try:
            self._process.stdin.close()
        except OSError:
            pass
        code = self._process.wait()
        message = self._read_log()
        self._log.close()
        if code != 0:
            raise VideoWriteError(f"FFmpeg encoding failed: {message}")

    def abort(self) -> None:
        self._process.kill()
        self._process.wait()
        self._log.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        if exc_type is None:
            self.close()
        else:
            self.abort()


def concat_segments(segments: list, output) -> None:
    """Join encoded segments, in list order, without re-encoding."""
    if not segments:
        raise VideoWriteError("There are no segments to merge.")
    missing = [s for s in segments if not Path(s).is_file()]
    if missing:
        raise VideoWriteError(f"Missing segment(s): {missing}")
    list_file = Path(output).with_suffix(".txt")
    lines = []
    for segment in segments:
        safe = Path(segment).resolve().as_posix().replace("'", "'\\''")
        lines.append(f"file '{safe}'")
    list_file.write_text("\n".join(lines), encoding="utf-8")
    try:
        result = run_ffmpeg(["-y", "-v", "error", "-f", "concat", "-safe", "0",
                             "-i", str(list_file), "-c", "copy", str(output)])
        if result.returncode != 0:
            raise VideoWriteError(f"Merging failed: {result.stderr.strip()[-500:]}")
    finally:
        list_file.unlink(missing_ok=True)


def mux_audio(video, audio_source, output, duration: float) -> bool:
    """Copy the processed video and add the original audio. False if that fails."""
    result = run_ffmpeg([
        "-y", "-v", "error", "-i", str(video), "-i", str(audio_source),
        "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac",
        "-t", f"{duration:.6f}", "-movflags", "+faststart", str(output)])
    if result.returncode != 0:
        Path(output).unlink(missing_ok=True)
        return False
    return True


def make_preview(source, target) -> None:
    """Browser-playable H.264 copy of a video (AVI/MOV often cannot be played)."""
    result = run_ffmpeg([
        "-y", "-v", "error", "-i", str(source), "-map", "0:v:0", "-map", "0:a:0?",
        "-vf", "scale=min(960\\,iw):-2", "-c:v", "libx264", "-preset", "ultrafast",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags", "+faststart", str(target)])
    if result.returncode != 0:
        raise VideoWriteError(f"Could not create a preview: {result.stderr.strip()[-300:]}")
