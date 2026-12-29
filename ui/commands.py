"""Implementation of the command-line interface (launched through cli.py)."""
import argparse
import sys

import config
from benchmarking.comparison import run_benchmark, save_report
from execution import distributed
from execution.coordinator import MODES, RunConfig, run_job
from processing.filters import OPERATIONS, FilterSettings
from processing.video_loader import (InvalidVideoError, prepare_video, probe_video,
                                     run_ffmpeg)


def make_sample(path: str, seconds: int, size: str) -> None:
    """Create a synthetic test video (moving pattern with a tone)."""
    result = run_ffmpeg([
        "-y", "-v", "error",
        "-f", "lavfi", "-i", f"testsrc2=size={size}:rate=30:duration={seconds}",
        "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}",
        "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-g", "60",
        "-c:a", "aac", "-shortest", path])
    if result.returncode != 0:
        raise SystemExit(result.stderr)
    print(f"Created {path}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Parallel and Distributed Video Processing")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("run", "benchmark"):
        sub = commands.add_parser(name)
        sub.add_argument("video")
        sub.add_argument("--ops", nargs="+", choices=OPERATIONS, default=["grayscale"])
        sub.add_argument("--blur-kernel", type=int, default=9)
        sub.add_argument("--brightness", type=int, default=30)
        sub.add_argument("--scale", type=float, default=0.5)
        sub.add_argument("--chunks-per-worker", type=int,
                         default=config.DEFAULT_CHUNKS_PER_WORKER)
        sub.add_argument("--ray-address", default=config.RAY_ADDRESS)
    commands.choices["run"].add_argument("--mode", choices=MODES, default="sequential")
    commands.choices["run"].add_argument("--workers", type=int,
                                         default=config.DEFAULT_WORKERS)
    commands.choices["benchmark"].add_argument("--workers", type=int, nargs="+",
                                               default=[1, 2, 4])
    commands.choices["benchmark"].add_argument("--repeats", type=int, default=1)
    sample = commands.add_parser("sample")
    sample.add_argument("path")
    sample.add_argument("--seconds", type=int, default=10)
    sample.add_argument("--size", default="1280x720")
    args = parser.parse_args(argv)

    if args.command == "sample":
        make_sample(args.path, args.seconds, args.size)
        return 0

    config.TEMP_DIR.mkdir(exist_ok=True)
    try:
        settings = FilterSettings(tuple(args.ops), args.scale, args.brightness,
                                  args.blur_kernel)
        info = prepare_video(probe_video(args.video), config.TEMP_DIR)
        base = RunConfig(chunks_per_worker=args.chunks_per_worker,
                         ray_address=args.ray_address)
        if args.command == "run":
            result = run_job(info, settings, RunConfig(
                mode=args.mode, workers=args.workers,
                chunks_per_worker=args.chunks_per_worker, ray_address=args.ray_address))
            print(f"Output     : {result.output_path}")
            print(f"Time       : {result.total_time:.2f} s")
            print(f"Throughput : {result.throughput:.1f} frames/s")
            print(f"Workers    : {result.workers}, chunks: {result.chunks}")
        else:
            report = run_benchmark(
                info, settings, MODES, args.workers, args.repeats, args.ray_address, base,
                on_progress=None)
            print(report["table"].round(3).to_string(index=False))
            csv_path, json_path = save_report(report)
            print(f"\nSaved {csv_path}\nSaved {json_path}")
    except (InvalidVideoError, ValueError, RuntimeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    finally:
        distributed.shutdown()
    return 0

