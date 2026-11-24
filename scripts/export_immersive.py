"""Build a portable, animated interface from real ORACLE engine states."""

from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "packages" / "simulation_core"))

from oracle_sim import WorldConfig, create_world, step_world  # noqa: E402
from scripts.export_replay import frame_of, localized_events, static_chart, static_map  # noqa: E402

TEMPLATE = ROOT / "apps" / "offline" / "immersive_template.html"


def export(path: Path) -> dict:
    config = WorldConfig.from_dict({
        "name": "Kestrel Basin",
        "template": "basin",
        "seed": 41027,
        "population": 120,
    })
    world = create_world(config, "immersive-replay", "2026-11-23T00:00:00+00:00")
    frames = [frame_of(world)]
    for _ in range(40):
        step_world(world)
        frames.append(frame_of(world))
    initial = frames[18]
    events = localized_events(world)
    data = {
        "width": config.width,
        "height": config.height,
        "seed": config.seed,
        "engine_version": world["engine_version"],
        "model_version": world["model_version"],
        "tiles": [
            [tile["biome"], tile["food_capacity"], tile["water_capacity"], tile["elevation"]]
            for tile in world["tiles"]
        ],
        "agents": [[agent["id"], agent["name"]] for agent in world["agents"]],
        "settlements": world["settlements"],
        "events": events,
        "frames": frames,
    }
    food = f"{initial['metric']['food_stock']:,}".replace(",", " ")
    water = f"{initial['metric']['water_stock']:,}".replace(",", " ")
    agent = initial["agents"][0]
    agent_name = world["agents"][0]["name"]
    last_reason = html.escape(agent[10])
    markup = TEMPLATE.read_text(encoding="utf-8")
    substitutions = {
        "__CSS__": (
            (ROOT / "apps" / "offline" / "immersive.css").read_text(encoding="utf-8")
            + "\n"
            + "\n".join(f".event-marker.tick-{tick} {{ left: {tick / 40 * 100:.3f}%; }}" for tick in range(41))
        ),
        "__JS__": (ROOT / "apps" / "offline" / "immersive.js").read_text(encoding="utf-8"),
        "__DATA__": json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c"),
        "__FALLBACK_MAP__": static_map(world, initial),
        "__INITIAL_POPULATION__": str(initial["metric"]["population"]),
        "__INITIAL_FOOD__": food,
        "__INITIAL_WATER__": water,
        "__INITIAL_ENERGY__": str(initial["metric"]["mean_energy"]),
        "__INITIAL_STRESS__": str(initial["metric"]["stressed_agents"]),
        "__INITIAL_CHART__": static_chart(frames, 18),
        "__INITIAL_AGENT_NAME__": html.escape(agent_name),
        "__INITIAL_AGENT_REASON__": last_reason,
        "__INITIAL_INSPECTOR__": (
            f'<div class="inspector-title"><div class="inspector-avatar">{html.escape("".join(part[0] for part in agent_name.split()))}</div>'
            f'<div><h3>{html.escape(agent_name)}</h3><p>AGENT 001 · TICK 0018</p></div></div>'
            f'<div class="inspector-label">OBJECTIF AU TICK ACTUEL</div><div class="objective">{html.escape(agent[8])}</div>'
            f'<div class="inspector-label">DÉCISION ENREGISTRÉE</div><div class="decision"><p>{last_reason}</p></div>'
        ),
        "__INITIAL_EVENTS__": "".join(
            f'<div class="event-row"><span>TX {event["tick"]:04d}</span><p>{html.escape(event["message"])}</p></div>'
            for event in reversed([event for event in events if event["tick"] <= 18][-3:])
        ),
    }
    for marker, value in substitutions.items():
        if marker not in markup:
            raise RuntimeError(f"Template marker missing: {marker}")
        markup = markup.replace(marker, value)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(markup, encoding="utf-8")
    return {
        "file": str(path),
        "bytes": path.stat().st_size,
        "ticks": len(frames),
        "agents": len(data["agents"]),
        "terrain_sectors": len(data["tiles"]),
        "initial_tick": 18,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Export immersive ORACLE replay.")
    parser.add_argument("--output", type=Path, default=ROOT / "ORACLE_Immersif.html")
    args = parser.parse_args()
    print(json.dumps(export(args.output), indent=2))


if __name__ == "__main__":
    main()

