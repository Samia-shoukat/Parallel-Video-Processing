# Viva guide

## The project in one minute

"A video is a sequence of independent images, so it can be divided by frame ranges. I run
the same processing function sequentially, with multiprocessing on one computer, and as Ray
tasks that can span several computers. A coordinator splits the video, hands out chunks,
retries failures, puts the segments back in order and measures speedup and efficiency."

## Demonstration script

1. On **Process video**, upload a video and show its details.
2. Run **Sequential**, then **Parallel**; point at the live chunk and worker counters.
3. Show **Task distribution** and the **Task log** tab: which process did which frames.
4. With **Parallel** selected, open **Advanced**, set fault injection to `crash`, run again, then then
   point at the retry notice, the red block in **Task distribution** and the **Task log** tab.
5. Run **Distributed** and show node, IP and PID per chunk.
6. Open **Benchmark** and explain a saved 3-trial report, including why it is not the
   ideal speedup. Use **Architecture** for the explanation diagrams.

Generate the demonstration video and run the benchmark beforehand, and close other programs.

## Where is each PDC concept?

| Concept | Where |
|---|---|
| Data decomposition | `processing/frame_utils.py: make_chunks` |
| Master/worker, dynamic scheduling | `execution/parallel.py: run_parallel` |
| Message passing | pipes in `parallel.py`, object store in `distributed.py` |
| Barrier synchronisation | merge starts only when `tracker.finished` |
| Avoiding race conditions | one output file per chunk; only the coordinator edits state |
| Remote tasks and actors | `distributed.py: process_chunk_remote`, `ProgressBoard` |
| Fault tolerance | `tracker.py: ChunkTracker.fail` |
| Performance metrics | `benchmarking/metrics.py` |

## Questions and answers

**Why processes and not threads?** CPython's Global Interpreter Lock lets only one thread
run Python bytecode at a time. Processes each have their own interpreter. (OpenCV releases
the GIL inside its functions, but processes also isolate crashes.)

**Is this data or task parallelism?** Data parallelism: the same operations on different
frames. Python and FFmpeg running at once inside one worker is a small pipeline parallelism.

**Where does it fit in Flynn's taxonomy?** MIMD hardware running an SPMD program.

**How is Ray different from multiprocessing?** Multiprocessing creates local processes that I
manage. Ray has a cluster-wide scheduler and object store; the same task can run on another
computer, so it cannot assume shared memory or files. On one computer it is only overhead.

**Why is your speedup not equal to the number of workers?** (1) Serial parts: merge, audio.
(2) Start-up and seeking overhead. (3) The test laptop has 2 physical cores; 4 logical CPUs
are hyper-threads sharing them. (4) The sequential baseline already uses about 1.4 cores
because the encoder is a separate process.

**Why more chunks than workers?** Load balancing: a fast worker takes another chunk instead
of waiting. Too many chunks add seeking and merging overhead (granularity trade-off).

**How is frame order kept?** Each chunk has an index; segments are merged in index order,
whatever order they finished in.

**How do you know the order is right?** The tests build a video in which every frame shows
its own number as black and white blocks, process it, and read the numbers back.

**Is there a race condition?** Workers share no writable data. The one shared resource is
the per-node video cache in Ray: it is written to a private file and then renamed
atomically.

**Can there be deadlock?** Workers never wait for each other, so there is no circular wait.
A hang for other reasons (for example no free CPU in the cluster) ends through the stall
timeout.

**What happens when a worker dies?** Parallel: the pipe closes, the chunk is queued again and
a new process starts. Distributed: Ray raises an error for that task and the coordinator
resubmits it. After 3 attempts the run is aborted.

**What if the coordinator dies?** The job is lost. It is a single point of failure; fixing it
would need checkpoints of completed segments.

**Gustafson's Law?** If the problem grows with the number of processors (longer or larger
videos), the serial share shrinks and scaling improves: S = p - f(p - 1).

**Which scales better here, weak or strong scaling?** The benchmark measures strong scaling
(fixed video, more workers). To show weak scaling, double the video length together with the
workers and see whether the time stays the same.
