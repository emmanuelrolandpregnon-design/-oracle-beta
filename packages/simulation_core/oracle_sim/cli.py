"""Run the simulation without the web application."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from .config import WorldConfig
from .engine import create_world, step_world, validate_state


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a deterministic ORACLE world.")
    parser.add_argument("--name", default="CLI World")
    parser.add_argument("--template", choices=("island", "basin", "frontier"), default="basin")
    parser.add_argument("--seed", type=int, default=41027)
    parser.add_argument("--population", type=int, default=120)
    parser.add_argument("--ticks", type=int, default=20)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if not 0 <= args.ticks <= 10_000:
        parser.error("--ticks must be between 0 and 10000")
    config = WorldConfig.from_dict({
        "name": args.name,
        "template": args.template,
        "seed": args.seed,
        "population": args.population,
    })
    world = create_world(config, "cli-world", datetime.now(timezone.utc).isoformat())
    for _ in range(args.ticks):
        step_world(world)
    validate_state(world)
    if args.output:
        args.output.write_text(json.dumps(world, separators=(",", ":")), encoding="utf-8")
    print(json.dumps({
        "world_id": world["id"],
        "seed": config.seed,
        "tick": world["tick"],
        "latest_metrics": world["metrics"][-1],
        "events": world["events"][-5:],
    }, indent=2))


if __name__ == "__main__":
    main()

