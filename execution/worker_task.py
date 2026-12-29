"""The unit of work. All three modes run exactly this function.

Only the way the calls are SCHEDULED differs between the modes, which is what
makes their execution times comparable.
"""
import os
from dataclasses import dataclass

import cv2

import config
from processing.filters import FilterSettings, apply_filters, output_size
from processing.frame_utils import Chunk
from processing.video_loader import read_frames
from processing.video_writer import FFmpegWriter


@dataclass(frozen=True)
class TaskSpec:
    """Everything (except the chunk itself) a worker needs to know."""
    settings: FilterSettings
    width: int      # source size
    height: int
    fps: float
    preset: str = config.ENCODER_PRESET
    crf: int = config.ENCODER_CRF


@dataclass(frozen=True)
class FaultSpec:
    """Deliberate failure used to demonstrate and test fault tolerance."""
    chunk_index: int = 0
    kind: str = "error"       # "error" raises an exception, "crash" kills the process
    fail_attempts: int = 1    # how many attempts fail before the chunk succeeds


class InjectedFault(RuntimeError):
    pass


def trigger_fault(fault: FaultSpec, chunk: Chunk, attempt: int) -> None:
    if fault and fault.chunk_index == chunk.index and attempt <= fault.fail_attempts:
        if fault.kind == "crash":
            os._exit(17)  # the worker disappears without any clean-up
        raise InjectedFault(f"Injected failure in chunk {chunk.index}, attempt {attempt}")


def process_chunk(input_path: str, chunk: Chunk, spec: TaskSpec, output_path,
                  on_frames=None, attempt: int = 1, fault: FaultSpec = None) -> int:
    """Decode, filter and encode one chunk. Returns the number of frames written."""
    cv2.setNumThreads(1)  # no hidden multithreading inside OpenCV
    width, height = output_size(spec.width, spec.height, spec.settings)
    count = None if chunk.is_last else chunk.count
    unreported = 0
    with FFmpegWriter(output_path, width, height, spec.fps, spec.preset, spec.crf) as writer:
        for frame in read_frames(input_path, chunk.start, count):
            writer.write(apply_filters(frame, spec.settings))
            unreported += 1
            if unreported >= config.PROGRESS_EVERY_FRAMES:
                if on_frames:
                    on_frames(unreported)
                unreported = 0
                trigger_fault(fault, chunk, attempt)
        trigger_fault(fault, chunk, attempt)
        if writer.frames == 0 or (not chunk.is_last and writer.frames != chunk.count):
            raise RuntimeError(f"Chunk {chunk.index}: expected {chunk.count} frames, "
                               f"decoded {writer.frames}. The video may be corrupted.")
    if unreported and on_frames:
        on_frames(unreported)
    return writer.frames
