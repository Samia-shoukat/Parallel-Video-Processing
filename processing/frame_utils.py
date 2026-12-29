"""Task decomposition: splitting a video into frame ranges (chunks)."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Chunk:
    index: int      # position in the final video
    start: int      # first frame number (0-based)
    count: int      # number of frames expected
    is_last: bool   # the last chunk reads until end of file


def make_chunks(total_frames: int, n_chunks: int, min_frames: int = 1) -> list:
    """Split ``total_frames`` into at most ``n_chunks`` contiguous, balanced ranges."""
    if total_frames < 1:
        raise ValueError("The video has no frames.")
    if n_chunks < 1:
        raise ValueError("The number of chunks must be at least 1.")
    n_chunks = max(1, min(n_chunks, total_frames // max(1, min_frames)))
    base, extra = divmod(total_frames, n_chunks)
    chunks, start = [], 0
    for index in range(n_chunks):
        count = base + (1 if index < extra else 0)
        chunks.append(Chunk(index, start, count, index == n_chunks - 1))
        start += count
    return chunks
