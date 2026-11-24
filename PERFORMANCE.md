# Performance measurements and targets

Measurements below were taken 2026-11-23 in this workspace on Linux x86_64, Python 3.11.2, two visible Intel Xeon 2.60 GHz CPUs. They are observations of `survival-grid-1`, not promises about a future product. Raw machine-readable results: [core benchmark](docs/benchmark-results.json) and [interactive service benchmark](docs/service-benchmark.json).

## Core execution

Command: `python3 scripts/benchmark.py --output docs/benchmark-results.json`. Each scenario ran three times in fresh processes with the same basin seed and geography. Generation was measured separately from three synchronous ticks. Times, throughput and CPU are medians of the three runs; peak RSS is the largest process maximum. This includes Python and retained histories for three ticks, but **excludes** database, HTTP, browser, GPU and queue costs.

| Initial agents | Generation | 3 ticks | Ticks/s | Decisions/s | One-core CPU | Peak RSS |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 0.0128 s | 0.0022 s | 1,356.28 | 135,628 | ≈100% | 15.5 MB |
| 1,000 | 0.0253 s | 0.0273 s | 109.71 | 109,706 | ≈100% | 18.3 MB |
| 10,000 | 0.1021 s | 0.3549 s | 8.45 | 84,539 | ≈100% | 47.9 MB |
| 50,000 | 0.3316 s | 2.1589 s | 1.39 | 69,480 | ≈99% | 179.9 MB |
| 100,000 | 0.7654 s | 4.7906 s | 0.63 | 62,622 | ≈99% | 345.4 MB |

These are short three-tick samples, so sub-10-ms results are especially noisy. CPU percentage is process CPU time divided by elapsed tick time; approximately 100% means one core was busy. The Python decision loop slows markedly at 10,000+ agents. These results do **not** establish viable interactive capacity at those sizes. Memory will rise further as the retained 64 decisions per agent fill.

## Interactive persistence path

Command: `python3 scripts/benchmark_service.py`. Three independent 500-agent basins were each generated, stepped ten times through `WorldService` and SQLite transactions, then snapshotted. Values below are medians except the slowest tick and byte sizes:

| Measurement | Observed |
| --- | ---: |
| World generation and initial write | 34.83 ms |
| Median persisted tick | 48.50 ms |
| Slowest of 30 persisted ticks | 175.49 ms |
| Snapshot write and checksum | 80.21 ms |
| Public world JSON payload after tick 10 | 261,085 bytes |
| SQLite database file after snapshot | 3,244,032 bytes |

This service test excludes HTTP transport and browser rendering. The live UI polls the full world every 750 ms while running. A full state response of this size is acceptable for a local demo, but wasteful on constrained networks or at higher scales. Browser frame rate, input latency, GPU memory, network throughput under load, queue latency and database load under concurrency were **not measured**. No WebGPU or Rust speed claim is warranted.

## Proposed performance gates

These are targets for the next measured release, not current achievements:

| Workflow | Target and measurement method |
| --- | --- |
| First interactive load | p95 <2.5 s on a midrange laptop and constrained 4G, measured with a real 500-agent saved world. |
| Navigation and input | p95 interaction response <100 ms; preserve input focus during live updates. |
| World read API | p95 <150 ms at 500 agents with concurrent read load; report payload size and DB time. |
| Live streaming | At most one full state load on entry; deltas or aggregated views thereafter, with bounded bytes/s and reconnect tests. |
| Map exploration | ≥45 FPS on a midrange laptop at the supported interactive size; ≥25 FPS on a weak device in Lite Mode. |
| Chart render | p95 <100 ms for a 512-point visible time window; downsample larger archives with preserved extrema. |
| Snapshot | p95 <1 s at the current interactive cap; checksum and restore validation required. |
| Worker operation | Explicit queue wait and tick latency distributions, plus memory ceiling per run. |

The current 2D Canvas renderer is the baseline fallback for a future 3D/GPU view. A production Lite Mode should reduce visual detail, polling frequency and animation while preserving inspection and exact metrics.

## Optimization order

1. Profile with representative worlds and browser traces. The current whole-world JSON write and transfer are likely first constraints.
2. Move high-frequency working state to independent workers and write metric/event batches plus periodic snapshots. Retain exact replay semantics.
3. Send bounded state deltas or aggregated tile layers; request agent detail on selection. Compress network payloads.
4. Use spatial indexing and density aggregation for large populations; render clusters or instanced marks, not detailed objects per agent.
5. Only after measured CPU profiles justify it, optimize hot policy loops with arrays/NumPy or Rust. GPU computation must keep a CPU fallback and documented deterministic guarantees.
6. Benchmark 3D/MapLibre/deck.gl layers against the 2D baseline before adding them to the default client.

