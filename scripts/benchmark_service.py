"""Measure the interactive persistence path with a real 500-agent world."""

from __future__ import annotations

import json
import statistics
import tempfile
import time
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "packages" / "simulation_core"))

from apps.api.service import WorldService  # noqa: E402


def measure() -> dict:
    with tempfile.TemporaryDirectory() as directory:
        database = Path(directory) / "oracle.db"
        service = WorldService(database)
        start = time.perf_counter()
        world = service.create_world({
            "name": "Interactive Benchmark",
            "template": "basin",
            "seed": 41027,
            "population": 500,
        })
        generation_ms = (time.perf_counter() - start) * 1_000
        world_id = world["id"]
        tick_times = []
        for _ in range(10):
            start = time.perf_counter()
            service.step(world_id)
            tick_times.append((time.perf_counter() - start) * 1_000)
        start = time.perf_counter()
        snapshot = service.create_snapshot(world_id, "Benchmark checkpoint")
        snapshot_ms = (time.perf_counter() - start) * 1_000
        public_bytes = len(json.dumps(service.get_world(world_id), separators=(",", ":")).encode())
        snapshot_row_bytes = database.stat().st_size
        result = {
            "population": 500,
            "ticks": 10,
            "generation_ms": round(generation_ms, 2),
            "tick_median_ms": round(statistics.median(tick_times), 2),
            "tick_max_ms": round(max(tick_times), 2),
            "snapshot_ms": round(snapshot_ms, 2),
            "world_response_bytes": public_bytes,
            "database_file_bytes_after_snapshot": snapshot_row_bytes,
            "snapshot_digest_prefix": snapshot["content_hash"][:12],
            "scope": "WorldService + SQLite serialization/transaction; no browser or HTTP transport",
        }
    return result


def main() -> None:
    samples = [measure() for _ in range(3)]
    numeric = ("generation_ms", "tick_median_ms", "snapshot_ms")
    result = {
        "population": 500,
        "ticks_per_repetition": 10,
        "repetitions": len(samples),
        **{key: round(statistics.median(sample[key] for sample in samples), 2) for key in numeric},
        "slowest_tick_ms": max(sample["tick_max_ms"] for sample in samples),
        "world_response_bytes": max(sample["world_response_bytes"] for sample in samples),
        "database_file_bytes_after_snapshot": max(sample["database_file_bytes_after_snapshot"] for sample in samples),
        "scope": "WorldService + SQLite serialization/transaction; no browser or HTTP transport",
        "samples": samples,
    }
    print(json.dumps({key: value for key, value in result.items() if key != "samples"}, indent=2))
    output = ROOT / "docs" / "service-benchmark.json"
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

