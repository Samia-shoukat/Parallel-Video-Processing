# Parallel and Distributed Video Processing System

A Parallel and Distributed Computing (PDC) course project. It applies real image-processing
operations to an uploaded video in three ways, and measures them against each other:

1. **Sequential**: one worker, one frame after another (the baseline).
2. **Parallel**: several processes on one computer, using Python `multiprocessing`.
3. **Distributed**: tasks scheduled by **Ray**, on one computer or a cluster.

For viva preparation read [docs/VIVA_GUIDE.md](docs/VIVA_GUIDE.md).

## Problem statement

Video processing is expensive: every second of 30 FPS video is 30 images that must be
decoded, filtered and encoded. A sequential program uses only a fraction of the available
hardware. The question is how much time is saved by dividing the work among several
workers, and what that division costs.

## Objectives

* Process real MP4, AVI and MOV files: grayscale, Gaussian blur, Canny edges, brightness, resize.
* Decompose a video into independent tasks and run them in all three modes.
* Keep frame order, frame count, frame rate and audio.
* Survive failing and crashing workers.
* Measure time, throughput, CPU, memory, speedup and efficiency, with no invented numbers.

## Installation (Windows, PowerShell)

Requires 64-bit Python 3.13 (the version this was built and tested with).
FFmpeg is installed automatically by the `imageio-ffmpeg` package.

```powershell
python -m venv .venv
```

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Running

Dashboard (opens at http://localhost:8501):

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Command line:

```powershell
.\.venv\Scripts\python.exe cli.py sample demo.mp4 --seconds 20 --size 1280x720
```

```powershell
.\.venv\Scripts\python.exe cli.py run demo.mp4 --mode parallel --workers 4 --ops blur edges
```

```powershell
.\.venv\Scripts\python.exe cli.py benchmark demo.mp4 --ops blur edges --workers 1 2 4 --repeats 3
```

Tests:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

## The dashboard

| Page | What it does |
|---|---|
| **Dashboard** | Totals from your runs, upload, recent projects (view and download) and a performance overview |
| **Process video** | A workspace: preview, details, live progress and results on the left; operations, execution mode and timings on the right |
| **Benchmark** | Run all modes; summary, time, speedup, resource and scaling charts, data table, saved reports, CSV/JSON export |
| **Architecture** | Diagrams of the pipeline, the three execution modes, chunking and crash recovery |

The **Speedup** tile on Process video appears only after the same video and operations have
been run in Sequential mode in the same session; otherwise it shows a dash. Cluster address and fault injection are under **Advanced**,
which appears when Parallel or Distributed is selected.

The Dashboard figures come from `outputs/run_history.json`, which records each run started in
the app (delete the file to reset them). The overview chart shows the newest saved benchmark.

Colours and spacing are defined once in `ui/theme.py` (light pastels: lavender, mint, peach and
cream) and mirrored in `.streamlit/config.toml`.

![Dashboard](docs/screenshots/dashboard.png)
![Process video](docs/screenshots/process.png)
![Benchmark](docs/screenshots/benchmark.png)
![Architecture](docs/screenshots/architecture.png)

## Sequential vs parallel vs distributed

| | Sequential | Parallel | Distributed |
|---|---|---|---|
| Workers | 1 | processes on one computer | Ray worker processes on one or many computers |
| Memory model | one address space | separate processes, shared disk | no shared memory or disk assumed |
| Communication | none | messages over pipes | object store and network (serialisation) |
| Scheduling | loop | our coordinator | our coordinator submits, Ray's scheduler places |
| Main overhead | none | process start, seeking, merging | the above plus data transfer |
| Scales beyond one machine | no | no | yes |

## System architecture

```
            Streamlit dashboard (ui/)        Command line (cli.py)
                          \                    /
                       Coordinator (execution/coordinator.py)
          probe -> split into chunks -> run -> merge in order -> add audio
              |                    |                        |
        sequential.py         parallel.py             distributed.py
        this process          N processes + pipes     Ray tasks + object store
              \____________________|________________________/
                      worker_task.process_chunk   (identical in all modes)
                      decode -> filters -> H.264 segment
```

```
app.py, cli.py        thin entry points
config.py             settings
processing/           video_loader, video_writer, filters, frame_utils (chunking)
execution/            worker_task, tracker, sequential, parallel, distributed, coordinator
benchmarking/         metrics (formulas), comparison (runs and integrity check)
utils/                validation, system_monitor
ui/                   dashboard (shell), views/ (three pages), theme, components,
                      charts, state, analytics, commands
tests/                automated tests
outputs/, temp/       results and temporary files
```

## How each mode works

**Task decomposition.** A video of N frames is split into contiguous frame ranges
(`workers x chunks-per-worker` of them). Filters need only the current frame, so chunks are
independent ("embarrassingly parallel" data decomposition).

**Sequential.** One chunk (the whole video), processed in the current process.

**Parallel.** The coordinator starts N processes, each with its own pipe. An idle worker is
given the next chunk (dynamic scheduling). Each worker opens the video, seeks to its first
frame and writes its **own** segment file, so no two processes write the same file and no
lock is needed. A closed pipe reveals a crashed worker: its chunk is queued again and a
replacement is started.

**Distributed.** The video is placed once in Ray's object store. Each chunk becomes a remote
task with `scheduling_strategy="SPREAD"`. A node fetches the video once into a local cache,
processes its range and returns the encoded segment as bytes. An actor (`ProgressBoard`)
collects progress. The coordinator resubmits failed tasks and never has more than
`workers` tasks in flight.

**Synchronisation and order.** Workers may finish in any order. Segments are named by chunk
index and merged in index order only after all have arrived (a barrier). Only the
coordinator changes the shared state.

**Fairness.** OpenCV threads, the decoder and the encoder are each limited to one thread, so
"N workers" means N units of parallelism. Even so, one worker is two processes (Python and
FFmpeg) that run at the same time, so the sequential baseline already uses more than one core.

## Running on several computers

> **Status:** Ray clusters on Windows are not officially supported by Ray. Connecting to a
> cluster by address was tried with a head node on this one computer only. Running across
> two physical machines has **not** been tested. Rehearse it before a demonstration.

Every computer needs the same Python version, the same `requirements.txt`, the same LAN and
a firewall rule that lets Python and `raylet.exe` communicate on the private network.
The project code itself is sent to the other nodes by Ray.

**Head computer** (also runs the dashboard). Replace `192.168.1.10` with its IP address:

```powershell
$env:RAY_ENABLE_WINDOWS_OR_OSX_CLUSTER = "1"
```

```powershell
.\.venv\Scripts\ray.exe get-auth-token --generate
```

```powershell
.\.venv\Scripts\ray.exe start --head --port=6379 --node-ip-address=192.168.1.10
```

**Each worker computer.** First copy the head's token file
`%USERPROFILE%\.ray\auth_token` to the same place on the worker (keep it private), then:

```powershell
$env:RAY_ENABLE_WINDOWS_OR_OSX_CLUSTER = "1"
```

```powershell
.\.venv\Scripts\ray.exe start --address=192.168.1.10:6379
```

In the dashboard choose **Distributed**, open **Advanced** and set **Ray cluster address** to `192.168.1.10:6379`
(or pass `--ray-address` to `cli.py`). The results list the host and IP that ran each chunk.
Stop Ray on each computer with:

```powershell
.\.venv\Scripts\ray.exe stop
```

## Benchmarking methodology

* Same input file, operations and encoder settings in every mode.
* Order: sequential, then parallel, then distributed. Ray is shut down before the first two.
* Several trials; the median is reported.
* **Timed:** splitting, processing, encoding, merging, audio. For parallel mode this includes
  starting the worker processes.
* **Not timed:** Ray start-up and warm-up (a cluster is a long-running service; the value is
  shown as `startup_s`), and the one-off conversion of files that cannot be seeked exactly.
* **CPU** is the average utilisation of the whole computer, so close other programs.
  **Memory** is the peak resident memory of the application and its children on this
  computer; remote nodes are not measured.
* **Integrity check:** every output is compared frame by frame with the sequential one
  (`frames_match`, `min_psnr_db`).

### Formulas

```
Speedup      S = T_sequential / T_parallel
Efficiency   E = S / p                    (p = number of workers)
Throughput     = frames / execution time
Amdahl's Law S(p) = 1 / (f + (1 - f) / p)     (f = serial fraction)
Karp-Flatt   e = (1/S - 1/p) / (1 - 1/p)      (serial fraction seen in a measurement)
```

### Amdahl's Law and overhead

Only part of a job can be divided. Here merging the segments, adding the audio and
coordinating are serial. If 10 % of the work is serial, no number of workers can give more
than 10x, and 4 workers give at most 1 / (0.1 + 0.9/4) = 3.08x.

Real programs also pay overhead that Amdahl's Law ignores: starting processes, seeking
(a worker decodes from the previous key frame to reach its first frame), copying data,
and several workers competing for the same cores, caches and disk. Because of this, more
workers can make a job **slower**, especially for short or small videos.

A measured `e` that grows with p means overhead is growing. `e` above 1 means the parallel
run was slower than the sequential one.

## Measured results

Measured on 25 December 2026 on the development laptop: Intel i5-6300U (**2 physical**, 4
logical cores), 7.7 GB RAM, Windows 10. Video: synthetic 1280x720, 600 frames, 30 FPS.
Operations: Gaussian blur (kernel 15) and Canny edges. Median of 3 trials.

| Mode | Workers | Time (s) | Speedup | Efficiency | Frames/s | CPU % | Memory (MB) |
|---|---|---|---|---|---|---|---|
| Sequential | 1 | 18.28 | 1.00 | 1.00 | 32.8 | 76 | 206 |
| Parallel | 1 | 19.19 | 0.95 | 0.95 | 31.3 | 78 | 247 |
| Parallel | 2 | 15.36 | 1.19 | 0.60 | 39.1 | 93 | 376 |
| Parallel | 4 | 12.64 | 1.45 | 0.36 | 47.5 | 94 | 635 |
| Distributed | 1 | 17.27 | 1.06 | 1.06 | 34.7 | 81 | 1129 |
| Distributed | 2 | 19.03 | 0.96 | 0.48 | 31.5 | 97 | 1318 |
| Distributed | 4 | 17.88 | 1.02 | 0.26 | 33.6 | 100 | 1785 |

What this shows: on a two-core laptop the CPU is nearly saturated at 2 workers, so speedup
stays far below linear. Ray on a single machine gave no useful gain here and needed about
three times the memory of parallel mode at 4 workers. On a 6-second 640x360 clip no
parallel or distributed run beat sequential. Your numbers will differ: run the benchmark on
the demonstration computer.

## Reliability

* Unsupported extensions, empty, oversized and corrupted files are rejected with a message.
* Variable-frame-rate files, and files where jumping to a frame lands on the wrong picture
  (seen with some AVI files), are converted once to a regular H.264 file.
* A failed chunk is retried twice; after that the run stops and no partial output is kept.
* A parallel or distributed run with no progress for 180 s is aborted.
* Frames are streamed one at a time, so video length does not determine worker memory.
* Temporary job folders are removed after success or failure.
* **Fault injection** (Advanced panel, in Parallel or Distributed mode) makes a chunk fail on purpose: `error` raises an
  exception, `crash` kills the worker process.

## Limitations

* Speedup is bounded by the physical cores; hyper-threads add much less than real cores.
* On a single computer distributed mode is normally slower than parallel mode: it does the
  same work plus Ray's communication.
* Outputs of different modes are visually the same but not bit-identical at the normal
  quality setting, because each segment is encoded separately. With lossless encoding they
  are bit-identical (covered by a test).
* Distributed mode keeps the whole input file in Ray's object store and in the
  coordinator's memory while sending it, so very large files need much RAM.
* Output is always H.264 MP4 with the first audio track. Odd sizes are padded by one pixel.
* Changing a setting in the dashboard during a run cancels that run.
* The dashboard has no login and listens on this computer only.

## Future improvements

* GPU filters (CUDA) and a comparison with CPU parallelism.
* Split at key frames and send each node only its own part of the file.
* Pipeline parallelism (decode, filter and encode as separate stages).
* Automatic chunk size from a short calibration run.
* A tested Linux multi-node deployment.

## Technologies

Python, OpenCV, NumPy, `multiprocessing`, Ray, Streamlit, FFmpeg (`imageio-ffmpeg`),
Plotly, pandas, psutil, pytest.
