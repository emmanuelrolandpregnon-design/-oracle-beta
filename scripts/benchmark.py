"""Benchmark core agent decisions in isolated subprocesses.

No browser, database, network or rendering cost is included. Large populations
are computational scenarios, not supported interactive world sizes.
"""

from __future__ import annotations

import argparse
import json
import resource
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packages" / "simulation_core"))

from oracle_sim import WorldConfig, create_world, step_world  # noqa: E402


def one(population: int, ticks: int) -> dict:
    config = WorldConfig.from_dict({
        "name": "Benchmark Basin", "template": "basin",
        "seed": 41027, "population": population,
    })
    start = time.perf_counter()
    world = create_world(config, "benchmark", "2026-01-01T00:00:00+00:00")
    generation_s = time.perf_counter() - start
    start = time.perf_counter()
    cpu_start = time.process_time()
    for _ in range(ticks):
        step_world(world)
    execution_s = time.perf_counter() - start
    cpu_s = time.process_time() - cpu_start
    return {
        "population": population,
        "ticks": ticks,
        "generation_s": round(generation_s, 4),
        "execution_s": round(execution_s, 4),
        "cpu_time_s": round(cpu_s, 4),
        "single_core_cpu_percent": round(cpu_s / execution_s * 100, 1),
        "ticks_per_second": round(ticks / execution_s, 2),
        "decisions_per_second": round(population * ticks / execution_s, 2),
        "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
        "final_population": world["metrics"][-1]["population"],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--one", type=int, help="Run one isolated population size.")
    parser.add_argument("--ticks", type=int, default=3)
    parser.add_argument("--repeat", type=int, default=3, help="Independent repetitions per population size.")
    parser.add_argument("--sizes", nargs="*", type=int, default=[100, 1_000, 10_000, 50_000, 100_000])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.one:
        print(json.dumps(one(args.one, args.ticks)))
        return
    if not 1 <= args.repeat <= 20:
        parser.error("--repeat must be between 1 and 20")
    results = []
    for size in args.sizes:
        samples = []
        for _ in range(args.repeat):
            completed = subprocess.run(
                [sys.executable, str(Path(__file__).resolve()), "--one", str(size), "--ticks", str(args.ticks)],
                check=True, capture_output=True, text=True,
            )
            samples.append(json.loads(completed.stdout))
        numeric = (
            "generation_s", "execution_s", "cpu_time_s", "single_core_cpu_percent",
            "ticks_per_second", "decisions_per_second",
        )
        result = {
            "population": size,
            "ticks": args.ticks,
            "repetitions": args.repeat,
            **{key: round(statistics.median(sample[key] for sample in samples), 4) for key in numeric},
            "peak_rss_mb": max(sample["peak_rss_mb"] for sample in samples),
            "final_population": samples[-1]["final_population"],
            "samples": samples,
        }
        results.append(result)
        print(json.dumps({key: value for key, value in result.items() if key != "samples"}), flush=True)
    report = {
        "measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": "survival-grid-1",
        "method": f"{args.ticks} core ticks after generation, {args.repeat} isolated repetitions per scenario; numeric values are medians, peak RSS is maximum",
        "results": results,
    }
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

