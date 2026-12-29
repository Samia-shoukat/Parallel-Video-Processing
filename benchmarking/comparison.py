"""Runs the same video and operations in all modes and compares the results."""
import json
import platform
import statistics
import time
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import psutil

import config
from benchmarking import metrics
from execution import distributed
from execution.coordinator import (DISTRIBUTED, PARALLEL, SEQUENTIAL, RunConfig,
                                   run_job)
from processing.filters import FilterSettings
from processing.video_loader import VideoInfo, read_frames


def plan_runs(modes, worker_counts) -> list:
    """Sequential first (the baseline); distributed last so that an idle Ray
    instance cannot disturb the other modes."""
    plan = []
    if SEQUENTIAL in modes:
        plan.append((SEQUENTIAL, 1))
    for mode in (PARALLEL, DISTRIBUTED):
        if mode in modes:
            plan.extend((mode, w) for w in sorted(set(worker_counts)))
    return plan


def compare_videos(reference: str, candidate: str) -> dict:
    """Frame-by-frame comparison of two outputs (PSNR in dB, higher = closer)."""
    lowest = float("inf")
    count_a = count_b = 0
    frames_b = read_frames(candidate, 0)
    for frame_a in read_frames(reference, 0):
        count_a += 1
        frame_b = next(frames_b, None)
        if frame_b is None:
            continue
        count_b += 1
        if frame_a.shape != frame_b.shape:
            return {"same_frame_count": False, "min_psnr": 0.0}
        error = np.mean((frame_a.astype(np.float32) - frame_b) ** 2)
        if error > 0:
            lowest = min(lowest, float(10 * np.log10(255.0 ** 2 / error)))
    count_b += sum(1 for _ in frames_b)
    return {"same_frame_count": count_a == count_b, "min_psnr": lowest}


def run_benchmark(info: VideoInfo, settings: FilterSettings, modes, worker_counts,
                  repeats: int = 1, ray_address: str = "", base: RunConfig = None,
                  verify: bool = True, on_progress=None) -> dict:
    """Measure every (mode, workers) combination ``repeats`` times."""
    if SEQUENTIAL not in modes:
        modes = (SEQUENTIAL, *modes)   # speedup needs a baseline
    base = base or RunConfig()
    plan = plan_runs(modes, worker_counts)
    total_runs = len(plan) * repeats
    raw, outputs, finished = [], {}, 0
    distributed.shutdown()
    try:
        for mode, workers in plan:
            for trial in range(1, repeats + 1):
                label = f"{mode}, {workers} worker(s), trial {trial}/{repeats}"

                def report(snapshot, label=label):
                    if on_progress:
                        on_progress(finished, total_runs, label, snapshot)

                result = run_job(info, settings, replace(
                    base, mode=mode, workers=workers, ray_address=ray_address),
                    report, output_dir=config.TEMP_DIR)
                finished += 1
                row = result.to_dict()
                for key in ("assignments", "warnings", "output_path"):
                    row.pop(key)
                row["trial"] = trial
                raw.append(row)
                key = (mode, workers)
                if key in outputs:
                    Path(result.output_path).unlink(missing_ok=True)
                else:
                    outputs[key] = result.output_path

        table = summarise(raw)
        if verify:
            reference = outputs[(SEQUENTIAL, 1)]
            checks = {key: compare_videos(reference, path) for key, path in outputs.items()}
            table["frames_match"] = [checks[(r.mode, r.workers)]["same_frame_count"]
                                     for r in table.itertuples()]
            table["min_psnr_db"] = [checks[(r.mode, r.workers)]["min_psnr"]
                                    for r in table.itertuples()]
    finally:
        for path in outputs.values():
            Path(path).unlink(missing_ok=True)

    report = {
        "created": time.strftime("%Y-%m-%d %H:%M:%S"),
        "video": {"name": Path(info.path).name, "width": info.width, "height": info.height,
                  "fps": info.fps, "frames": info.frame_count},
        "operations": settings.describe(),
        "machine": {"physical_cores": psutil.cpu_count(logical=False),
                    "logical_cores": psutil.cpu_count(),
                    "ram_gb": round(psutil.virtual_memory().total / 1024 ** 3, 1),
                    "os": platform.platform(), "opencv": cv2.__version__},
        "ray_cluster": ray_address or "local",
        "repeats": repeats,
        "table": table,
        "raw": pd.DataFrame(raw),
    }
    return report


def summarise(raw: list) -> pd.DataFrame:
    """Median of the trials, plus speedup and efficiency against sequential."""
    groups = {}
    for row in raw:
        groups.setdefault((row["mode"], row["workers"]), []).append(row)
    if (SEQUENTIAL, 1) not in groups:
        raise ValueError("A sequential measurement is required as the baseline.")

    def median(rows, column):
        return statistics.median(r[column] for r in rows)

    baseline = median(groups[(SEQUENTIAL, 1)], "total_time")
    table = []
    for (mode, workers), rows in groups.items():
        seconds = median(rows, "total_time")
        ratio = metrics.speedup(baseline, seconds)
        table.append({
            "mode": mode, "workers": workers, "time_s": seconds,
            "speedup": ratio, "efficiency": metrics.efficiency(ratio, workers),
            "serial_fraction": metrics.karp_flatt(ratio, workers),
            "throughput_fps": median(rows, "throughput"),
            "cpu_avg_pct": median(rows, "cpu_avg"),
            "memory_mb": median(rows, "memory_mb"),
            "startup_s": median(rows, "startup_time"),
            "merge_s": median(rows, "merge_time"),
        })
    return pd.DataFrame(table)


def save_report(report: dict, folder: Path = None) -> tuple:
    """Write the measurements to CSV (table) and JSON (everything)."""
    folder = Path(folder or config.OUTPUT_DIR / "benchmarks")
    folder.mkdir(parents=True, exist_ok=True)
    stem = f"benchmark_{time.strftime('%Y%m%d_%H%M%S')}"
    csv_path, json_path = folder / f"{stem}.csv", folder / f"{stem}.json"
    report["table"].to_csv(csv_path, index=False)
    data = {k: v for k, v in report.items() if k not in ("table", "raw")}
    # to_json turns NaN / infinity into null, which keeps the file valid JSON
    data["table"] = json.loads(report["table"].to_json(orient="records"))
    data["raw"] = json.loads(report["raw"].to_json(orient="records"))
    json_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return csv_path, json_path
