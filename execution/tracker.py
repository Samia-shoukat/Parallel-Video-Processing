"""Coordinator state: the task queue, retries, progress and assignment log."""
import time
from collections import deque


class ExecutionError(RuntimeError):
    """A chunk failed more often than allowed, or the run stalled."""


class ChunkTracker:
    """Bookkeeping owned by the single coordinating process.

    Workers never touch this object. They send messages, and only the
    coordinator updates the state, so no locks are required.
    """

    def __init__(self, chunks: list, total_frames: int, max_retries: int, on_progress=None):
        self.chunks = {c.index: c for c in chunks}
        self.pending = deque(c.index for c in chunks)
        self.attempts = {c.index: 0 for c in chunks}
        self.frames = {c.index: 0 for c in chunks}
        self.done = {}                # index -> frames written
        self.active = {}              # index -> worker label
        self.assignments = []         # one row per attempt
        self.total_frames = total_frames
        self.max_retries = max_retries
        self.retries = 0
        self.status = "Starting"
        self.started = time.perf_counter()
        self.last_activity = self.started
        self._on_progress = on_progress
        self._last_emit = 0.0
        self._rows = {}

    @property
    def finished(self) -> bool:
        return len(self.done) == len(self.chunks)

    def next_chunk(self):
        """Take the next waiting chunk, or None. Returns (chunk, attempt)."""
        if not self.pending:
            return None
        index = self.pending.popleft()
        self.attempts[index] += 1
        return self.chunks[index], self.attempts[index]

    def assign(self, index: int, worker: str) -> None:
        self.active[index] = worker
        row = {"chunk": index, "first_frame": self.chunks[index].start,
               "frames": self.chunks[index].count, "attempt": self.attempts[index],
               "worker": worker, "status": "running", "seconds": None, "error": ""}
        self._rows[index] = (row, time.perf_counter())
        self.assignments.append(row)
        self.touch()

    def set_worker(self, index: int, worker: str) -> None:
        """Record which worker actually picked up a running chunk."""
        self.active[index] = worker
        self._rows[index][0]["worker"] = worker
        self.touch()

    def add_frames(self, index: int, count: int) -> None:
        self.frames[index] += count
        self.touch()

    def complete(self, index: int, frames: int, worker: str = None, seconds: float = None):
        row, began = self._rows[index]
        self.done[index] = frames
        self.frames[index] = frames
        self.active.pop(index, None)
        row.update(status="done", frames=frames,
                   seconds=round(seconds if seconds is not None
                                 else time.perf_counter() - began, 3))
        if worker:
            row["worker"] = worker
        self.touch()
        self.emit(force=True)

    def fail(self, index: int, error: str) -> None:
        """Re-queue a failed chunk, or abort when it has no retries left."""
        row, began = self._rows[index]
        row.update(status="failed", error=error,
                   seconds=round(time.perf_counter() - began, 3))
        self.active.pop(index, None)
        self.frames[index] = 0
        if self.attempts[index] > self.max_retries:
            raise ExecutionError(f"Chunk {index} failed {self.attempts[index]} times. "
                                 f"Last error: {error}")
        self.retries += 1
        self.pending.appendleft(index)
        self.touch()
        self.emit(force=True)

    def touch(self) -> None:
        self.last_activity = time.perf_counter()

    def check_stalled(self, timeout: float) -> None:
        if time.perf_counter() - self.last_activity > timeout:
            raise ExecutionError(f"No progress for {timeout:.0f} s. Check that the "
                                 "workers are alive and the cluster has free CPUs.")

    def snapshot(self) -> dict:
        return {
            "status": self.status,
            "processed_frames": sum(self.frames.values()),
            "total_frames": self.total_frames,
            "completed_chunks": len(self.done),
            "total_chunks": len(self.chunks),
            "active_workers": len({w for w in self.active.values()
                                   if not w.startswith("waiting")}),
            "retries": self.retries,
            "elapsed": time.perf_counter() - self.started,
        }

    def emit(self, force: bool = False) -> None:
        now = time.perf_counter()
        if self._on_progress and (force or now - self._last_emit >= 0.2):
            self._last_emit = now
            self._on_progress(self.snapshot())
