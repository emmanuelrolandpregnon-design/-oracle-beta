"""Export a self-contained, read-only replay from the real Python model."""

from __future__ import annotations

import argparse
import copy
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packages" / "simulation_core"))

from oracle_sim import WorldConfig, create_world, step_world  # noqa: E402

TEMPLATE = ROOT / "apps" / "offline" / "replay_template.html"
PALETTE = {
    "sea": "#102c37",
    "mountain": "#858982",
    "highland": "#747565",
    "river": "#3f7a83",
    "forest": "#305d4d",
    "dryland": "#836e52",
    "grassland": "#587359",
}


def frame_of(world: dict) -> dict:
    return {
        "metric": dict(world["metrics"][-1]),
        "food": [tile["food"] for tile in world["tiles"]],
        "water": [tile["water"] for tile in world["tiles"]],
        "agents": [
            [
                agent["x"], agent["y"], agent["alive"], agent["energy"],
                agent["hunger"], agent["thirst"], agent["food"], agent["water"],
                agent["goal"], agent["last_action"],
                agent["history"][-1]["reason"] if agent["history"] else "État initial.",
            ]
            for agent in world["agents"]
        ],
    }


def static_map(world: dict, initial: dict) -> str:
    parts = []
    for index, tile in enumerate(world["tiles"]):
        x, y = tile["x"] * 20, tile["y"] * 20
        parts.append(
            f'<rect class="tile" data-index="{index}" x="{x}" y="{y}" '
            f'width="20" height="20" fill="{PALETTE[tile["biome"]]}"/>'
        )
    parts.append('<g id="agent-points">')
    for index, agent in enumerate(initial["agents"]):
        if not agent[2]:
            continue
        color = "#fff4ba" if index == 0 else "#e5f6e5"
        radius = 4 if index == 0 else 2.2
        parts.append(
            f'<circle class="agent-dot" data-agent="{index}" '
            f'cx="{agent[0] * 20 + 10}" cy="{agent[1] * 20 + 10}" '
            f'r="{radius}" fill="{color}" opacity=".9"/>'
        )
    parts.append("</g>")
    for settlement in world["settlements"]:
        x, y = settlement["x"] * 20 + 10, settlement["y"] * 20 + 10
        parts.append(
            f'<circle cx="{x}" cy="{y}" r="7" fill="#0d1d24" stroke="#a8e4dc" stroke-width="2" pointer-events="none"/>'
            f'<circle cx="{x}" cy="{y}" r="2" fill="#c7eee4" pointer-events="none"/>'
            f'<text x="{x + 12}" y="{y + 3}" fill="#eff8ef" font-size="10" font-weight="700" '
            f'font-family="monospace" pointer-events="none">{html.escape(settlement["name"].upper())}</text>'
        )
    return "".join(parts)


def static_chart(frames: list[dict], tick: int) -> str:
    rows = [frame["metric"] for frame in frames[: tick + 1]]
    values = [value for row in rows for value in (row["food_stock"], row["water_stock"])]
    minimum, maximum = min(values), max(values)
    padding = max(1, (maximum - minimum) * 0.15)
    low, high = max(0, minimum - padding), maximum + padding

    def x(index: int) -> float:
        return 44 + index * 560 / (len(rows) - 1)

    def y(value: int) -> float:
        return 8 + (high - value) * 139 / (high - low)

    parts = []
    for index in range(4):
        yy = 8 + index * 139 / 3
        value = round(high - index * (high - low) / 3)
        parts.append(
            f'<line x1="44" x2="606" y1="{yy:.2f}" y2="{yy:.2f}" '
            f'stroke="#2c3b44" stroke-dasharray="3 5"/>'
            f'<text x="38" y="{yy + 3:.2f}" text-anchor="end" fill="#71858d" '
            f'font-size="9" font-family="monospace">{value:,}</text>'
        )
    for key, color in (("food_stock", "#e4bb80"), ("water_stock", "#81bce9")):
        points = " ".join(
            f'{"L" if index else "M"}{x(index):.2f} {y(row[key]):.2f}'
            for index, row in enumerate(rows)
        )
        parts.append(f'<path d="{points}" fill="none" stroke="{color}" stroke-width="2"/>')
    parts.append(
        '<text x="44" y="173" fill="#71858d" font-size="9" font-family="monospace">TX 0000</text>'
        f'<text x="606" y="173" text-anchor="end" fill="#71858d" font-size="9" font-family="monospace">TX {tick:04d}</text>'
    )
    return "".join(parts)


def static_inspector(world: dict) -> str:
    agent = world["agents"][0]
    initials = "".join(part[0] for part in agent["name"].split())
    decisions = "".join(
        f'<div class="kv"><span>TX {decision["tick"]:04d} · {html.escape(decision["action"])}</span>'
        f'<strong>{html.escape(decision["reason"])}</strong></div>'
        for decision in reversed(agent["history"][-3:])
    )
    return (
        f'<div class="identity"><div class="avatar">{html.escape(initials)}</div>'
        f'<h3 class="inspector-name">{html.escape(agent["name"])}</h3>'
        f'<p class="inspector-id">{agent["id"]} · SECTEUR {agent["x"]:02d}:{agent["y"]:02d} · VIVANT</p></div>'
        '<div class="section-label">Objectif actuel</div>'
        f'<div class="reason">{html.escape(agent["goal"])}</div>'
        '<div class="section-label">État interne · échelle 0–100</div>'
        f'<div class="kv"><span>Énergie</span><strong>{agent["energy"]}</strong></div>'
        f'<div class="kv"><span>Faim</span><strong>{agent["hunger"]}</strong></div>'
        f'<div class="kv"><span>Soif</span><strong>{agent["thirst"]}</strong></div>'
        '<div class="section-label">Réserves transportées</div>'
        f'<div class="kv"><span>Nourriture / eau</span><strong>{agent["food"]} / {agent["water"]}</strong></div>'
        '<div class="section-label">Décisions enregistrées</div>'
        + decisions
    )


def static_events(events: list[dict], tick: int) -> str:
    output = []
    for event in reversed([event for event in events if event["tick"] <= tick][-5:]):
        output.append(
            f'<div class="event"><time>TX {event["tick"]:04d}</time>'
            f'<p>{html.escape(event["message"])}</p></div>'
        )
    return "".join(output)


def static_agent_rows(world: dict) -> str:
    rows = []
    for index, agent in enumerate(world["agents"][:12]):
        rows.append(
            f'<tr data-agent="{index}" {"class=active" if index == 0 else ""}>'
            f'<td>{html.escape(agent["name"])}</td>'
            f'<td>{agent["x"]:02d}:{agent["y"]:02d}</td>'
            f'<td>{html.escape(agent["goal"])}</td>'
            f'<td>{agent["energy"]}</td><td>{agent["hunger"]}</td><td>{agent["thirst"]}</td>'
            f'<td>{html.escape(agent["last_action"])}</td></tr>'
        )
    return "".join(rows)


def localized_events(world: dict) -> list[dict]:
    observations = {row["tick"]: row for row in world["metrics"]}
    translated = []
    for event in world["events"]:
        tick = event["tick"]
        kind = event["type"]
        if kind == "world_created":
            habitable = sum(
                tile["biome"] not in ("sea", "mountain")
                for tile in world["tiles"]
            )
            message = f"Monde généré avec {len(world['agents'])} agents et {habitable} secteurs habitables."
        elif kind == "activity_summary":
            metric = observations[tick]
            message = (
                f"{metric['moves']} déplacements, {metric['forages']} récoltes de nourriture "
                f"et {metric['water_collections']} collectes d’eau pendant ce tick."
            )
        elif kind == "deaths":
            count = int(event["message"].split()[0])
            message = f"{count} agent{'s' if count > 1 else ''} décédé{'s' if count > 1 else ''} après des besoins non satisfaits."
        elif kind in ("need_pressure", "need_recovery"):
            metric = observations[tick]
            direction = "dépassé" if kind == "need_pressure" else "repassé sous"
            message = (
                f"Le stress des besoins est {direction} le seuil de 20 % : "
                f"{metric['stressed_agents']} agents sur {metric['population']}."
            )
        else:
            message = event["message"]
        translated.append({"tick": tick, "type": kind, "message": message})
    return translated


def export(path: Path) -> dict:
    config = WorldConfig.from_dict({
        "name": "Kestrel Basin",
        "template": "basin",
        "seed": 41027,
        "population": 120,
    })
    world = create_world(config, "offline-replay", "2026-11-23T00:00:00+00:00")
    frames = [frame_of(world)]
    initial_world: dict | None = None
    for _ in range(40):
        step_world(world)
        frames.append(frame_of(world))
        if world["tick"] == 18:
            initial_world = {
                "agents": copy.deepcopy(world["agents"]),
            }
    assert initial_world is not None
    initial = frames[18]
    events = localized_events(world)
    data = {
        "width": config.width,
        "height": config.height,
        "seed": config.seed,
        "engine_version": world["engine_version"],
        "model_version": world["model_version"],
        "tiles": [
            [tile["biome"], tile["food_capacity"], tile["water_capacity"]]
            for tile in world["tiles"]
        ],
        "agents": [[agent["id"], agent["name"]] for agent in world["agents"]],
        "events": events,
        "frames": frames,
    }
    raw_data = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    markup = TEMPLATE.read_text(encoding="utf-8")
    substitutions = {
        "__POPULATION__": f"{initial['metric']['population']:,}".replace(",", " "),
        "__FOOD_STOCK__": f"{initial['metric']['food_stock']:,}".replace(",", " "),
        "__WATER_STOCK__": f"{initial['metric']['water_stock']:,}".replace(",", " "),
        "__STRESSED__": str(initial["metric"]["stressed_agents"]),
        "__STATIC_MAP__": static_map(world, initial),
        "__STATIC_CHART__": static_chart(frames, 18),
        "__STATIC_INSPECTOR__": static_inspector(initial_world),
        "__STATIC_EVENTS__": static_events(events, 18),
        "__STATIC_AGENT_ROWS__": static_agent_rows(initial_world),
        "__DATA__": raw_data,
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
        "recorded_ticks": len(frames),
        "agents": len(data["agents"]),
        "initial_tick": 18,
        "initial_population": initial["metric"]["population"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Export a portable ORACLE replay page.")
    parser.add_argument("--output", type=Path, default=ROOT / "ORACLE_Apercu.html")
    args = parser.parse_args()
    print(json.dumps(export(args.output), indent=2))


if __name__ == "__main__":
    main()

