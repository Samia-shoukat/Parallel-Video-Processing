"""A small log of the runs started in the dashboard, so that the home page can
show real recent projects and totals. Writing it must never affect a run."""
import base64
import json
import time
from pathlib import Path

import cv2

import config

LIMIT = 100


def _file() -> Path:
    return Path(config.OUTPUT_DIR) / "run_history.json"


def load() -> list:
    """Newest first. A missing or damaged log is simply empty."""
    try:
        entries = json.loads(_file().read_text(encoding="utf-8"))
        return [e for e in entries if isinstance(e, dict) and "video" in e and "status" in e]
    except (OSError, ValueError, TypeError):
        return []


def _append(entry: dict) -> None:
    entry["time"] = time.strftime("%Y-%m-%d %H:%M")
    try:
        entries = [entry, *load()][:LIMIT]
        _file().parent.mkdir(parents=True, exist_ok=True)
        partial = _file().with_suffix(".part")
        partial.write_text(json.dumps(entries), encoding="utf-8")
        partial.replace(_file())
    except OSError:
        pass


def thumbnail(path) -> str:
    """The first frame as a small JPEG data URI, or "" if it cannot be read."""
    capture = cv2.VideoCapture(str(path))
    try:
        ok, frame = capture.read()
        if not ok:
            return ""
        ok, data = cv2.imencode(".jpg", cv2.resize(frame, (104, 76), interpolation=cv2.INTER_AREA))
        return "data:image/jpeg;base64," + base64.b64encode(data.tobytes()).decode() if ok else ""
    except cv2.error:
        return ""
    finally:
        capture.release()


def record_result(video: str, operations: str, result, speedup) -> None:
    _append({"video": video, "operations": operations, "mode": result.mode,
             "workers": result.workers, "status": "completed",
             "seconds": result.total_time, "cpu": result.cpu_avg, "speedup": speedup,
             "frames": result.frames, "output": result.output_path,
             "thumb": thumbnail(result.output_path)})


def record_failure(video: str, operations: str, mode: str) -> None:
    _append({"video": video, "operations": operations, "mode": mode, "status": "failed"})


def totals(entries: list) -> dict:
    """Headline numbers; None where nothing has been measured yet."""
    done = [e for e in entries if e["status"] == "completed"]
    # speedup of a sequential run is 1 by definition, so it says nothing
    faster = [e["speedup"] for e in done if e["mode"] != "sequential" and e.get("speedup")]
    return {"videos": len({e["video"] for e in entries}),
            "speedup": sum(faster) / len(faster) if faster else None,
            "cpu": sum(e["cpu"] for e in done) / len(done) if done else None,
            "success": len(done) / len(entries) if entries else None,
            "runs": len(entries), "compared": len(faster)}
