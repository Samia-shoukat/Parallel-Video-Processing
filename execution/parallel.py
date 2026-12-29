"""Mode B - Parallel: several processes on ONE computer (Python multiprocessing).

Pattern: master/worker with dynamic scheduling.
  * The coordinator (master) holds the queue of chunks.
  * Each worker process has a private two-way Pipe to the coordinator.
  * An idle worker receives the next chunk, so faster workers do more chunks.
  * A dead worker is noticed because its pipe closes; its chunk is re-queued
    and a replacement process is started.
"""
import multiprocessing as mp
import os
import time
import traceback
from multiprocessing.connection import wait
from pathlib import Path

import psutil

import config
from execution.tracker import ChunkTracker, ExecutionError
from execution.worker_task import FaultSpec, TaskSpec, process_chunk
from processing.frame_utils import make_chunks


def worker_main(conn, input_path: str, spec: TaskSpec, fault: FaultSpec) -> None:
    """Entry point of a worker process: receive chunk, process it, report."""
    conn.send(("ready", os.getpid()))
    while True:
        message = conn.recv()
        if message is None:          # poison pill: no more work
            break
        chunk, attempt, output_path = message
        started = time.perf_counter()
        try:
            frames = process_chunk(
                input_path, chunk, spec, output_path,
                on_frames=lambda n: conn.send(("frames", chunk.index, n)),
                attempt=attempt, fault=fault)
            conn.send(("done", chunk.index, frames, time.perf_counter() - started))
        except Exception as error:   # report to the coordinator, stay alive
            conn.send(("error", chunk.index, f"{type(error).__name__}: {error}",
                       traceback.format_exc()))
    conn.close()


def _kill_children(pid: int) -> None:
    try:
        children = psutil.Process(pid).children(recursive=True)
        for child in children:
            child.kill()
        psutil.wait_procs(children, timeout=5)
    except psutil.Error:
        pass


class _Worker:
    def __init__(self, context, number: int, args: tuple):
        self.number = number
        self.conn, child = context.Pipe()
        self.process = context.Process(target=worker_main, args=(child, *args), daemon=True)
        self.process.start()
        child.close()                # so that a dead child produces EOF on our end
        self.chunk_index = None
        self.ready = False

    @property
    def label(self) -> str:
        return f"Worker-{self.number} (PID {self.process.pid})"

    def stop(self) -> None:
        try:
            if self.process.is_alive() and self.chunk_index is None and self.ready:
                self.conn.send(None)
                self.process.join(timeout=5)
        except OSError:
            pass
        if self.process.is_alive():
            _kill_children(self.process.pid)   # its FFmpeg encoder
            self.process.terminate()
            self.process.join(timeout=5)
        self.conn.close()


def run_parallel(input_path: str, total_frames: int, spec: TaskSpec, job_dir: Path,
                 workers: int, chunks_per_worker: int = config.DEFAULT_CHUNKS_PER_WORKER,
                 max_retries: int = config.MAX_RETRIES, fault: FaultSpec = None,
                 on_progress=None, stall_timeout: float = config.STALL_TIMEOUT_S) -> dict:
    if workers < 1:
        raise ValueError("At least one worker is required.")
    chunks = make_chunks(total_frames, workers * chunks_per_worker, config.MIN_CHUNK_FRAMES)
    tracker = ChunkTracker(chunks, total_frames, max_retries, on_progress)
    tracker.status = f"Starting {workers} worker processes"
    tracker.emit(force=True)

    # "spawn" is the only start method on Windows; using it everywhere keeps
    # behaviour identical on all operating systems.
    context = mp.get_context("spawn")
    args = (input_path, spec, fault)
    segments = {c.index: job_dir / f"segment_{c.index:05d}.mp4" for c in chunks}
    pool = {}
    next_number = 0
    startup_time = None
    began = time.perf_counter()

    def add_worker():
        nonlocal next_number
        next_number += 1
        worker = _Worker(context, next_number, args)
        pool[worker.conn] = worker

    def dispatch(worker):
        task = tracker.next_chunk()
        if task is None:
            return
        chunk, attempt = task
        worker.chunk_index = chunk.index
        tracker.assign(chunk.index, worker.label)
        worker.conn.send((chunk, attempt, str(segments[chunk.index])))

    def lost(worker):
        """The process died: give its chunk back and start a replacement."""
        worker.process.join(timeout=5)
        code = worker.process.exitcode
        del pool[worker.conn]
        worker.conn.close()
        if not worker.ready:
            raise ExecutionError(f"A worker process could not start (exit code {code}).")
        if worker.chunk_index is not None:
            tracker.fail(worker.chunk_index, f"{worker.label} crashed (exit code {code})")
        if not tracker.finished:
            add_worker()

    try:
        for _ in range(min(workers, len(chunks))):
            add_worker()
        while not tracker.finished:
            for conn in wait(list(pool), timeout=0.2):
                worker = pool[conn]
                try:
                    message = conn.recv()
                    kind = message[0]
                    if kind == "ready":
                        worker.ready = True
                        if startup_time is None and all(w.ready for w in pool.values()):
                            startup_time = time.perf_counter() - began
                        tracker.status = "Processing chunks in parallel"
                        tracker.touch()
                        dispatch(worker)
                    elif kind == "frames":
                        tracker.add_frames(message[1], message[2])
                    elif kind == "done":
                        worker.chunk_index = None
                        tracker.complete(message[1], message[2], seconds=message[3])
                        dispatch(worker)
                    elif kind == "error":
                        worker.chunk_index = None
                        tracker.fail(message[1], message[2])
                        dispatch(worker)
                except (EOFError, OSError):
                    lost(worker)
            # A re-queued chunk can be picked up by a worker that was idle.
            for worker in list(pool.values()):
                if worker.ready and worker.chunk_index is None and tracker.pending:
                    dispatch(worker)
            tracker.check_stalled(stall_timeout)
            tracker.emit()
    finally:
        for worker in list(pool.values()):
            worker.stop()

    return {"segments": [segments[i] for i in sorted(segments)], "tracker": tracker,
            "startup_time": startup_time or 0.0}
