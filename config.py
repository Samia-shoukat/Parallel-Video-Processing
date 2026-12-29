"""Central configuration. Values can be overridden with environment variables."""
import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
TEMP_DIR = ROOT_DIR / "temp"
OUTPUT_DIR = ROOT_DIR / "outputs"

ALLOWED_EXTENSIONS = (".mp4", ".avi", ".mov")
MAX_FILE_MB = int(os.environ.get("PDVP_MAX_FILE_MB", "500"))

# Workers
LOGICAL_CORES = os.cpu_count() or 1
MAX_WORKERS = max(8, LOGICAL_CORES)
DEFAULT_WORKERS = min(4, max(2, LOGICAL_CORES))
DEFAULT_CHUNKS_PER_WORKER = 2
MIN_CHUNK_FRAMES = 10

# Encoding (identical for all three modes so that outputs are comparable)
ENCODER_PRESET = "veryfast"
ENCODER_CRF = 20

# Fault tolerance
MAX_RETRIES = 2
STALL_TIMEOUT_S = float(os.environ.get("PDVP_STALL_TIMEOUT", "180"))
PROGRESS_EVERY_FRAMES = 10

# Ray. Empty string = start a private Ray instance on this computer.
# For a multi-machine cluster use the head node address, e.g. "192.168.1.10:6379".
RAY_ADDRESS = os.environ.get("RAY_ADDRESS", "")
