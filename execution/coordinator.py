"""Central coordinator: runs one job in the requested mode, then reassembles it.

Timeline of a job (all of it is inside the measured execution time):
    split into chunks -> process chunks -> merge segments in order -> add audio
The last two steps are serial for every mode (see Amdahl's Law).
"""
import shutil
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path

import config
from execution import distributed
from execution.parallel import run_parallel
from execution.sequential import run_sequential
from execution.worker_task import FaultSpec, TaskSpec
from processing.filters import FilterSettings, output_size
from processing.video_loader import VideoInfo, probe_video
from processing.video_writer import concat_segments, mux_audio
from utils.system_monitor import SystemMonitor, remove_tree
from utils.validation import validate_workers

SEQUENTIAL, PARALLEL, DISTRIBUTED = "sequential", "parallel", "distributed"
MODES = (SEQUENTIAL, PARALLEL, DISTRIBUTED)


@dataclass(frozen=True)
class RunConfig:
    mode: str = SEQUENTIAL
    workers: int = 1
    chunks_per_worker: int = config.DEFAULT_CHUNKS_PER_WORKER
    ray_address: str = ""
    max_retries: int = config.MAX_RETRIES
    fault: FaultSpec = None
    preset: str = config.ENCODER_PRESET
    crf: int = config.ENCODER_CRF


@dataclass
class RunResult:
    mode: str
    workers: int
    output_path: str
    total_time: float       # seconds, what speedup is computed from
    startup_time: float     # worker start-up (parallel: included, Ray: excluded)
    process_time: float
    merge_time: float
    frames: int
    throughput: float       # frames per second
    chunks: int
    retries: int
    cpu_avg: float
    cpu_peak: float
    memory_mb: float
    audio_preserved: bool
    assignments: list = field(default_factory=list)
    warnings: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def run_job(info: VideoInfo, settings: FilterSettings, run: RunConfig,
            on_progress=None, output_dir: Path = None) -> RunResult:
    """Process a (prepared) video and return the output file with measurements."""
    if run.mode not in MODES:
        raise ValueError(f"Unknown mode '{run.mode}'.")
    workers = 1 if run.mode == SEQUENTIAL else validate_workers(run.workers)
    output_dir = Path(output_dir or config.OUTPUT_DIR)
    output_dir.mkdir(parents=True, exist_ok=True)
    job_id = uuid.uuid4().hex[:8]
    job_dir = config.TEMP_DIR / f"job_{job_id}"
    job_dir.mkdir(parents=True)
    output = output_dir / f"{Path(info.path).stem}_{run.mode}_{workers}w_{job_id}.mp4"
    spec = TaskSpec(settings, info.width, info.height, info.fps, run.preset, run.crf)

    try:
        startup_time = 0.0
        if run.mode == DISTRIBUTED:
            # A Ray cluster is a long-running service, so starting it is
            # reported separately and not counted as execution time.
            began = time.perf_counter()
            distributed.connect(run.ray_address, workers)
            distributed.warm_up(workers)
            startup_time = time.perf_counter() - began

        with SystemMonitor(include_existing_children=run.mode == DISTRIBUTED) as monitor:
            began = time.perf_counter()
            common = (info.path, info.frame_count, spec, job_dir)
            if run.mode == SEQUENTIAL:
                outcome = run_sequential(*common, on_progress=on_progress)
            else:
                engine = run_parallel if run.mode == PARALLEL else distributed.run_distributed
                outcome = engine(*common, workers=workers,
                                 chunks_per_worker=run.chunks_per_worker,
                                 max_retries=run.max_retries, fault=run.fault,
                                 on_progress=on_progress)
            processed = time.perf_counter()

            tracker = outcome["tracker"]
            tracker.status = "Merging segments in original order"
            tracker.emit(force=True)
            frames = sum(tracker.done.values())
            video_only = job_dir / "video_only.mp4"
            concat_segments(outcome["segments"], video_only)
            warnings, audio = [], False
            if info.has_audio:
                audio = mux_audio(video_only, info.path, output, frames / info.fps)
                if not audio:
                    warnings.append("The original audio could not be preserved.")
            if not audio:
                shutil.move(video_only, output)
            finished = time.perf_counter()

        _check_output(output, info, settings, frames)
        if frames != info.frame_count:
            warnings.append(f"The container lists {info.frame_count} frames but "
                            f"{frames} could be decoded.")
        tracker.status = "Completed"
        tracker.emit(force=True)
        total = finished - began
        return RunResult(
            mode=run.mode, workers=workers, output_path=str(output), total_time=total,
            startup_time=startup_time or outcome["startup_time"],
            process_time=processed - began, merge_time=finished - processed,
            frames=frames, throughput=frames / total, chunks=len(tracker.chunks),
            retries=tracker.retries, cpu_avg=monitor.cpu_average, cpu_peak=monitor.cpu_peak,
            memory_mb=monitor.peak_memory_mb, audio_preserved=audio,
            assignments=tracker.assignments, warnings=warnings)
    except BaseException:
        output.unlink(missing_ok=True)   # never leave a half-written result
        raise
    finally:
        remove_tree(job_dir)


def _check_output(output: Path, info: VideoInfo, settings: FilterSettings, frames: int):
    result = probe_video(output)
    expected = output_size(info.width, info.height, settings)
    if result.frame_count != frames:
        raise RuntimeError(f"Integrity check failed: {result.frame_count} frames in the "
                           f"output, {frames} processed.")
    if (result.width, result.height) != expected:
        raise RuntimeError(f"Integrity check failed: output is {result.width}x"
                           f"{result.height}, expected {expected[0]}x{expected[1]}.")
