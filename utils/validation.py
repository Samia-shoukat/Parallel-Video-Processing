"""Checks on user input before any processing starts."""
import re
from pathlib import Path

import config
from processing.video_loader import InvalidVideoError


def validate_upload(filename: str, size_bytes: int) -> str:
    """Check extension and size. Returns a safe file name."""
    suffix = Path(filename).suffix.lower()
    if suffix not in config.ALLOWED_EXTENSIONS:
        allowed = ", ".join(e[1:].upper() for e in config.ALLOWED_EXTENSIONS)
        raise InvalidVideoError(f"Unsupported format '{suffix or filename}'. Use {allowed}.")
    if size_bytes <= 0:
        raise InvalidVideoError("The file is empty.")
    if size_bytes > config.MAX_FILE_MB * 1024 * 1024:
        raise InvalidVideoError(f"The file is larger than {config.MAX_FILE_MB} MB.")
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", Path(filename).stem).strip("_")[:50]
    return f"{stem or 'video'}{suffix}"


def validate_workers(workers: int) -> int:
    if not 1 <= int(workers) <= config.MAX_WORKERS:
        raise ValueError(f"Workers must be between 1 and {config.MAX_WORKERS}.")
    return int(workers)
