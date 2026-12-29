"""Samples CPU utilisation and memory while a run is in progress."""
import shutil
import threading
import time
from pathlib import Path

import psutil


class SystemMonitor:
    """CPU: whole computer, 0-100 %. Memory: resident memory of this application
    and its child processes (workers and FFmpeg).

    Shared pages are counted once per process, so the memory figure is an upper
    bound. Remote cluster nodes are not measured.
    """

    def __init__(self, interval: float = 0.2, include_existing_children: bool = False):
        self.interval = interval
        self.include_existing = include_existing_children
        self._stop = threading.Event()
        self._thread = None
        self.cpu_samples = []
        self.peak_memory = 0

    def _children(self) -> list:
        try:
            return psutil.Process().children(recursive=True)
        except psutil.Error:
            return []

    def _sample_memory(self) -> None:
        total = psutil.Process().memory_info().rss
        for child in self._children():
            if child.pid in self._ignore:
                continue
            try:
                total += child.memory_info().rss
            except psutil.Error:
                pass  # the process ended between listing and reading
        self.peak_memory = max(self.peak_memory, total)

    def _loop(self) -> None:
        while not self._stop.wait(self.interval):
            self.cpu_samples.append(psutil.cpu_percent(interval=None))
            self._sample_memory()

    def __enter__(self):
        # Idle helper processes that existed before the run (e.g. an idle Ray
        # instance) must not be charged to a sequential or parallel run.
        self._ignore = set() if self.include_existing else {c.pid for c in self._children()}
        psutil.cpu_percent(interval=None)  # first call only sets the reference point
        self._began = time.perf_counter()
        self._sample_memory()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._thread.join()
        if not self.cpu_samples or time.perf_counter() - self._began < self.interval:
            self.cpu_samples.append(psutil.cpu_percent(interval=None))
        self._sample_memory()

    @property
    def cpu_average(self) -> float:
        return sum(self.cpu_samples) / len(self.cpu_samples) if self.cpu_samples else 0.0

    @property
    def cpu_peak(self) -> float:
        return max(self.cpu_samples, default=0.0)

    @property
    def peak_memory_mb(self) -> float:
        return self.peak_memory / 1024 / 1024


def remove_tree(folder: Path, attempts: int = 20) -> None:
    """Delete a temporary folder. Windows keeps files locked for a moment after
    the process using them has ended, so retry briefly."""
    for _ in range(attempts):
        shutil.rmtree(folder, ignore_errors=True)
        if not Path(folder).exists():
            return
        time.sleep(0.25)


def remove_stale(folder: Path, older_than_hours: float = 12) -> None:
    """Delete left-over temporary files, e.g. from a run that was killed."""
    limit = time.time() - older_than_hours * 3600
    for entry in Path(folder).glob("*"):
        try:
            if entry.name == ".gitkeep" or entry.stat().st_mtime > limit:
                continue
            shutil.rmtree(entry) if entry.is_dir() else entry.unlink()
        except OSError:
            pass
