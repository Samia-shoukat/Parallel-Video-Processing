"""Mode A - Sequential: one worker processes every frame, one after another."""
import os
from pathlib import Path

from execution.tracker import ChunkTracker
from execution.worker_task import TaskSpec, process_chunk
from processing.frame_utils import make_chunks


def run_sequential(input_path: str, total_frames: int, spec: TaskSpec, job_dir: Path,
                   on_progress=None) -> dict:
    """Process the whole video as a single chunk inside the current process."""
    tracker = ChunkTracker(make_chunks(total_frames, 1), total_frames, 0, on_progress)
    chunk, attempt = tracker.next_chunk()
    tracker.assign(chunk.index, f"main process (PID {os.getpid()})")
    tracker.status = "Processing frames one by one"
    segment = job_dir / "segment_00000.mp4"

    def report(count):
        tracker.add_frames(chunk.index, count)
        tracker.emit()

    frames = process_chunk(input_path, chunk, spec, segment, report, attempt)
    tracker.complete(chunk.index, frames)
    return {"segments": [segment], "tracker": tracker, "startup_time": 0.0}
