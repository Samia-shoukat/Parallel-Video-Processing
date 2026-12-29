"""Mode C - Distributed: tasks scheduled by Ray across one or many computers.

How this differs from Mode B:
  * Workers are managed by a Ray cluster (scheduler + object store), not by us.
  * No shared memory or shared disk is assumed. The input video travels to the
    workers through Ray's object store, and encoded segments travel back.
  * A task is an independent remote function call that Ray may place on any
    node. The same code runs on one laptop or on ten machines.
"""
import hashlib
import os
import shutil
import socket
import tempfile
import time
import uuid
from pathlib import Path

import ray
from ray.util.scheduling_strategies import NodeAffinitySchedulingStrategy

import config
from execution.tracker import ChunkTracker
from execution.worker_task import FaultSpec, TaskSpec, process_chunk
from processing.frame_utils import Chunk, make_chunks

_connection = None  # (address, num_cpus) of the current ray.init


def connect(address: str = "", workers: int = 1) -> None:
    """Start a local Ray instance, or join the cluster at ``address``."""
    global _connection
    address = (address or "").strip()
    cpus = None if address else max(config.LOGICAL_CORES, workers)
    if ray.is_initialized():
        if _connection and _connection[0] == address and (address or _connection[1] >= cpus):
            return
        shutdown()
    if address:
        # Ship this project's code to the other machines.
        ray.init(address=address, log_to_driver=False, runtime_env={
            "working_dir": str(config.ROOT_DIR),
            "excludes": [".venv", "temp", "outputs", "tests", ".git", "docs"],
        })
    else:
        ray.init(num_cpus=cpus, include_dashboard=False, log_to_driver=False,
                 runtime_env={"env_vars": {"PYTHONPATH": str(config.ROOT_DIR)}})
    _connection = (address, cpus)


def shutdown() -> None:
    global _connection
    if ray.is_initialized():
        ray.shutdown()
    _connection = None


def cluster_nodes() -> list:
    return [{"node": n["NodeManagerHostname"], "ip": n["NodeManagerAddress"],
             "cpus": n["Resources"].get("CPU", 0), "head": bool(
                 n["Resources"].get("node:__internal_head__"))}
            for n in ray.nodes() if n["Alive"]]


@ray.remote(num_cpus=0)
class ProgressBoard:
    """An actor that collects progress messages from the running tasks."""

    def __init__(self):
        self.events = []

    def report(self, event: tuple) -> None:
        self.events.append(event)

    def drain(self) -> list:
        events, self.events = self.events, []
        return events


def _cache_dir() -> Path:
    """Node-local scratch space."""
    folder = Path(tempfile.gettempdir()) / "pdvp_cache"
    folder.mkdir(exist_ok=True)
    return folder


def _local_copy(video_ref, name: str) -> str:
    """Fetch the video from the object store once per machine."""
    folder = _cache_dir()
    target = folder / name
    if not target.exists():
        partial = folder / f"{name}.{os.getpid()}.part"
        partial.write_bytes(ray.get(video_ref))
        try:
            os.replace(partial, target)        # atomic: readers see all or nothing
        except OSError:
            partial.unlink(missing_ok=True)    # another worker created it first
            if not target.exists():
                raise
    return str(target)


@ray.remote(num_cpus=1, max_retries=0)  # retries are handled by our coordinator
def process_chunk_remote(video_refs: list, name: str, chunk: Chunk, spec: TaskSpec,
                         attempt: int, fault: FaultSpec, board) -> dict:
    """Ray task: runs on any node of the cluster."""
    node = ray.get_runtime_context().get_node_id()
    worker = (f"{socket.gethostname()} / {ray.util.get_node_ip_address()} "
              f"(PID {os.getpid()})")
    board.report.remote(("started", chunk.index, attempt, worker))
    started = time.perf_counter()
    source = _local_copy(video_refs[0], name)
    with tempfile.TemporaryDirectory(dir=_cache_dir(), prefix=f"{name}_",
                                     ignore_cleanup_errors=True) as folder:
        segment = Path(folder) / "segment.mp4"
        frames = process_chunk(
            source, chunk, spec, segment,
            on_frames=lambda n: board.report.remote(("frames", chunk.index, attempt, n)),
            attempt=attempt, fault=fault)
        data = segment.read_bytes()
    return {"data": data, "frames": frames, "worker": worker, "node": node,
            "seconds": time.perf_counter() - started}


@ray.remote(num_cpus=0)
def _delete_cached(name: str) -> None:
    """Remove this job's video copy and any work folder a killed task left."""
    for entry in _cache_dir().glob(f"{name}*"):
        if entry.is_dir():
            shutil.rmtree(entry, ignore_errors=True)
        else:
            entry.unlink(missing_ok=True)


@ray.remote(num_cpus=1)
def _warm_up() -> int:
    import cv2  # noqa: F401 - load the heavy libraries before timing starts
    time.sleep(0.3)
    return os.getpid()


def warm_up(workers: int) -> None:
    ray.get([_warm_up.remote() for _ in range(workers)], timeout=config.STALL_TIMEOUT_S)


def run_distributed(input_path: str, total_frames: int, spec: TaskSpec, job_dir: Path,
                    workers: int, chunks_per_worker: int = config.DEFAULT_CHUNKS_PER_WORKER,
                    max_retries: int = config.MAX_RETRIES, fault: FaultSpec = None,
                    on_progress=None, stall_timeout: float = config.STALL_TIMEOUT_S) -> dict:
    """Coordinate Ray tasks. ``workers`` = maximum tasks running at the same time."""
    if workers < 1:
        raise ValueError("At least one worker is required.")
    chunks = make_chunks(total_frames, workers * chunks_per_worker, config.MIN_CHUNK_FRAMES)
    tracker = ChunkTracker(chunks, total_frames, max_retries, on_progress)
    tracker.status = "Sending the video to the Ray object store"
    tracker.emit(force=True)

    payload = Path(input_path).read_bytes()
    digest = hashlib.sha1(payload).hexdigest()[:12]
    name = f"{digest}_{uuid.uuid4().hex[:6]}{Path(input_path).suffix}"
    video_ref = ray.put(payload)
    del payload
    board = ProgressBoard.remote()
    segments = {c.index: job_dir / f"segment_{c.index:05d}.mp4" for c in chunks}
    running = {}      # ObjectRef -> (chunk index, attempt)

    def submit():
        while tracker.pending and len(running) < workers:
            chunk, attempt = tracker.next_chunk()
            tracker.assign(chunk.index, "waiting for the Ray scheduler")
            ref = process_chunk_remote.options(scheduling_strategy="SPREAD").remote(
                [video_ref], name, chunk, spec, attempt, fault, board)
            running[ref] = (chunk.index, attempt)

    def read_board():
        for kind, index, attempt, value in ray.get(board.drain.remote(), timeout=30):
            # Ignore late messages from attempts that already ended.
            if attempt != tracker.attempts[index] or index not in tracker.active:
                continue
            if kind == "started":
                tracker.set_worker(index, value)
            else:
                tracker.add_frames(index, value)

    try:
        submit()
        tracker.status = "Ray workers processing tasks"
        while not tracker.finished:
            ready, _ = ray.wait(list(running), num_returns=1, timeout=0.2)
            read_board()
            for ref in ready:
                index, _attempt = running.pop(ref)
                try:
                    result = ray.get(ref)
                except ray.exceptions.RayError as error:
                    # RayTaskError (exception in task) or WorkerCrashedError / node loss
                    cause = getattr(error, "cause", None) or error
                    tracker.fail(index, f"{type(cause).__name__}: "
                                        f"{str(cause).strip().splitlines()[0][:200]}")
                else:
                    segments[index].write_bytes(result["data"])
                    tracker.complete(index, result["frames"], result["worker"],
                                     result["seconds"])
            submit()
            tracker.check_stalled(stall_timeout)
            tracker.emit()
    finally:
        for ref in running:
            ray.cancel(ref, force=True)
        if running:    # let cancelled tasks end before their files are removed
            ray.wait(list(running), num_returns=len(running), timeout=10)
        ray.kill(board)
        cleanup = [_delete_cached.options(
            scheduling_strategy=NodeAffinitySchedulingStrategy(n["NodeID"], soft=True)
        ).remote(name) for n in ray.nodes() if n["Alive"]]
        ray.wait(cleanup, num_returns=len(cleanup), timeout=10)

    return {"segments": [segments[i] for i in sorted(segments)], "tracker": tracker,
            "startup_time": 0.0}
