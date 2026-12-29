"""Read-only views of measured results. No new measurements are invented here."""
import json
from pathlib import Path

import pandas as pd

import config
from benchmarking import metrics


def baseline_key(upload_id, settings) -> str:
    return f"{upload_id}|{settings!r}"


def speedup_against(baselines: dict, key: str, result):
    """Speedup of a single run, only if the same video and operations were
    also run sequentially in this session. Otherwise None."""
    if result.mode == "sequential":
        return 1.0
    baseline = (baselines or {}).get(key)
    return metrics.speedup(baseline, result.total_time) if baseline else None


def worker_summary(assignments: list, process_time: float) -> pd.DataFrame:
    """Chunks, frames, busy time and busy share of the processing phase per worker."""
    done = [row for row in assignments if row["status"] == "done"]
    if not done:
        return pd.DataFrame(columns=["worker", "chunks", "frames", "busy_seconds", "busy_share"])
    summary = pd.DataFrame(done).groupby("worker", sort=False).agg(
        chunks=("chunk", "count"), frames=("frames", "sum"),
        busy_seconds=("seconds", "sum")).reset_index()
    summary["busy_share"] = (summary["busy_seconds"] / process_time).clip(upper=1.0)
    return summary


def saved_reports(folder: Path = None) -> list:
    """Benchmark JSON files written earlier, newest first."""
    folder = Path(folder or config.OUTPUT_DIR / "benchmarks")
    return sorted(folder.glob("benchmark_*.json"), reverse=True)


def load_report(path: Path) -> dict:
    """Rebuild a report from disk in the shape run_benchmark returns."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    table = pd.DataFrame(data["table"])
    for column in table.columns.drop("mode"):
        if column != "frames_match":
            table[column] = pd.to_numeric(table[column], errors="coerce")
    data["table"] = table
    data["files"] = (Path(path).with_suffix(".csv"), Path(path))
    return data


def load_summary(path: Path) -> dict:
    """Date, video name and operations of a saved report, for lists."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return {"created": data["created"], "video": data["video"]["name"],
                "operations": data["operations"]}
    except (OSError, ValueError, KeyError):
        return {"created": "unreadable", "video": Path(path).name, "operations": ""}


def report_title(path: Path) -> str:
    saved = load_summary(path)
    video = saved["video"] if len(saved["video"]) <= 28 else saved["video"][:25] + "…"
    return f"{saved['created']}  ·  {video}  ·  {saved['operations']}"


def configuration_label(mode: str, workers: int) -> str:
    return "Sequential" if mode == "sequential" else f"{mode.title()} · {workers}w"
