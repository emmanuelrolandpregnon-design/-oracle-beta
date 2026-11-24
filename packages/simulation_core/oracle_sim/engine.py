"""Deterministic tick execution, agent policy, and state invariants."""

from __future__ import annotations

import math
import random
from collections import Counter

from .config import ENGINE_VERSION, MODEL_VERSION, SCHEMA_VERSION, WorldConfig
from .geography import generate_settlements, generate_tiles
from .metrics import observe

FIRST_NAMES = (
    "Mira", "Iven", "Sora", "Kael", "Neri", "Tarin", "Elya", "Ronan",
    "Lio", "Vera", "Asha", "Darin", "Maren", "Oren", "Tessa", "Silas",
    "Nika", "Joren", "Alia", "Cato", "Rhea", "Milo", "Zara", "Bren",
)
LAST_NAMES = (
    "Vale", "Soren", "Voss", "Hale", "Nadir", "Kest", "Arlen", "Morrow",
    "Thorne", "Meri", "Dellen", "Rook", "Aven", "Sable", "Corin", "Tallow",
)
HISTORY_LIMIT = 64
METRIC_LIMIT = 512
EVENT_LIMIT = 200


def _mix(seed: int, tick: int, index: int, x: int = 0, y: int = 0) -> float:
    """Stable pseudo-random tie breaker. No mutable RNG state is used after generation."""
    n = (
        seed ^ (tick * 0x9E3779B1) ^ (index * 0x85EBCA77)
        ^ (x * 0xC2B2AE3D) ^ (y * 0x27D4EB2F)
    ) & 0xFFFFFFFF
    n ^= n >> 16
    n = (n * 0x7FEB352D) & 0xFFFFFFFF
    n ^= n >> 15
    n = (n * 0x846CA68B) & 0xFFFFFFFF
    n ^= n >> 16
    return n / 0xFFFFFFFF


def create_world(config: WorldConfig, world_id: str, created_at: str) -> dict:
    """Generate a reproducible initial world. ID and timestamp are caller supplied."""
    tiles = generate_tiles(config)
    settlements = generate_settlements(config, tiles)
    rng = random.Random(config.seed ^ 0x13F0)
    habitable = [
        tile for tile in tiles
        if tile["biome"] not in ("sea", "mountain")
    ]
    near_settlement = {
        settlement["id"]: [
            tile for tile in habitable
            if math.hypot(tile["x"] - settlement["x"], tile["y"] - settlement["y"]) <= 6.5
        ]
        for settlement in settlements
    }
    agents = []
    for index in range(config.population):
        settlement = settlements[index % len(settlements)]
        location = rng.choice(near_settlement[settlement["id"]] or habitable)
        agents.append({
            "id": f"ag-{index + 1:05d}",
            "name": f"{FIRST_NAMES[index % len(FIRST_NAMES)]} {LAST_NAMES[(index // len(FIRST_NAMES)) % len(LAST_NAMES)]}",
            "x": location["x"],
            "y": location["y"],
            "settlement_id": settlement["id"],
            "alive": True,
            "energy": rng.randint(65, 95),
            "hunger": rng.randint(8, 30),
            "thirst": rng.randint(8, 30),
            "food": 1,
            "water": 1,
            "goal": "Establish supplies",
            "last_action": "initialized",
            "history": [],
        })
    world = {
        "schema_version": SCHEMA_VERSION,
        "engine_version": ENGINE_VERSION,
        "model_version": MODEL_VERSION,
        "id": world_id,
        "name": config.name,
        "config": config.to_dict(),
        "created_at": created_at,
        "tick": 0,
        "status": "paused",
        "speed": 2.0,
        "tiles": tiles,
        "settlements": settlements,
        "agents": agents,
        "metrics": [],
        "events": [{
            "tick": 0,
            "type": "world_created",
            "message": f"{config.name} generated with {len(agents)} agents and {len(habitable)} habitable sectors.",
        }],
    }
    world["metrics"].append(observe(world))
    validate_state(world)
    return world


def _neighbors(world: dict, x: int, y: int) -> list[dict]:
    width = world["config"]["width"]
    height = world["config"]["height"]
    tiles = world["tiles"]
    output = []
    for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
        nx, ny = x + dx, y + dy
        if 0 <= nx < width and 0 <= ny < height:
            tile = tiles[ny * width + nx]
            if tile["biome"] != "sea":
                output.append(tile)
    return output


def _move_target(world: dict, agent: dict, index: int, resource: str) -> dict | None:
    neighbors = _neighbors(world, agent["x"], agent["y"])
    if not neighbors:
        return None
    seed = world["config"]["seed"]
    tick = world["tick"]

    def score(tile: dict) -> float:
        preferred = tile[resource] / max(1, tile[f"{resource}_capacity"])
        secondary = tile["food" if resource == "water" else "water"] / max(
            1, tile["food_capacity" if resource == "water" else "water_capacity"]
        )
        return preferred * 2.5 + secondary * 0.3 + _mix(seed, tick, index, tile["x"], tile["y"]) * 0.45

    return max(neighbors, key=score)


def _choose_action(world: dict, agent: dict, index: int) -> tuple[str, str, str, dict | None]:
    tile = world["tiles"][agent["y"] * world["config"]["width"] + agent["x"]]
    hunger = agent["hunger"]
    thirst = agent["thirst"]
    energy = agent["energy"]

    if thirst >= 48 and agent["water"] > 0:
        return "Secure water", "drink", f"Thirst {thirst}; carried water {agent['water']}.", None
    if thirst >= 38 and tile["water"] > 0 and agent["water"] < 3:
        return "Secure water", "collect_water", f"Thirst {thirst}; local water {tile['water']}.", None
    if thirst >= 38 and agent["water"] == 0:
        target = _move_target(world, agent, index, "water")
        return "Find water", "move" if target else "rest", f"Thirst {thirst}; local water {tile['water']}.", target
    if hunger >= 54 and agent["food"] > 0:
        return "Secure food", "eat", f"Hunger {hunger}; carried food {agent['food']}.", None
    if hunger >= 42 and tile["food"] > 0 and agent["food"] < 3:
        return "Secure food", "forage", f"Hunger {hunger}; local food {tile['food']}.", None
    if hunger >= 42 and agent["food"] == 0:
        target = _move_target(world, agent, index, "food")
        return "Find food", "move" if target else "rest", f"Hunger {hunger}; local food {tile['food']}.", target
    if energy < 28:
        return "Recover energy", "rest", f"Energy {energy} below rest threshold 28.", None
    if agent["water"] < 2 and tile["water"] > 0:
        return "Build water reserve", "collect_water", f"Carried water {agent['water']}; local water {tile['water']}.", None
    if agent["food"] < 2 and tile["food"] > 0:
        return "Build food reserve", "forage", f"Carried food {agent['food']}; local food {tile['food']}.", None
    if energy < 64:
        return "Recover energy", "rest", f"Energy {energy} below reserve threshold 64.", None
    resource = "water" if thirst > hunger else "food"
    target = _move_target(world, agent, index, resource)
    return "Explore nearby land", "move" if target else "rest", f"Supplies adequate; exploring toward {resource}.", target


def _execute(agent: dict, tile: dict, action: str, target: dict | None) -> None:
    if action == "drink":
        agent["water"] -= 1
        agent["thirst"] = max(0, agent["thirst"] - 56)
    elif action == "eat":
        agent["food"] -= 1
        agent["hunger"] = max(0, agent["hunger"] - 48)
        agent["energy"] = min(100, agent["energy"] + 9)
    elif action == "collect_water":
        if tile["water"] <= 0:
            raise AssertionError("Water stock was exhausted before collection.")
        tile["water"] -= 1
        agent["water"] += 1
    elif action == "forage":
        if tile["food"] <= 0:
            raise AssertionError("Food stock was exhausted before foraging.")
        tile["food"] -= 1
        agent["food"] += 1
    elif action == "move":
        if target is None:
            raise AssertionError("A move requires an accessible destination.")
        agent["x"], agent["y"] = target["x"], target["y"]
        agent["energy"] = max(0, agent["energy"] - 3)
    elif action == "rest":
        agent["energy"] = min(100, agent["energy"] + 15)
    else:
        raise AssertionError(f"Unknown action: {action}")


def step_world(world: dict) -> dict:
    """Advance one tick in place. Sequential resource contention is rotated by tick."""
    if world["engine_version"] != ENGINE_VERSION or world["model_version"] != MODEL_VERSION:
        raise ValueError("World engine/model version is incompatible with this runtime.")
    world["tick"] += 1
    tick = world["tick"]
    config = world["config"]
    if tick % config["regrowth_ticks"] == 0:
        for tile in world["tiles"]:
            if tile["biome"] == "sea":
                continue
            if tile["food"] < tile["food_capacity"]:
                tile["food"] += 1
            if tile["water"] < tile["water_capacity"]:
                tile["water"] += 1

    counts: Counter[str] = Counter()
    new_deaths = 0
    agents = world["agents"]
    start = tick % len(agents) if agents else 0
    for offset in range(len(agents)):
        index = (start + offset) % len(agents)
        agent = agents[index]
        if not agent["alive"]:
            continue
        before = {
            "x": agent["x"], "y": agent["y"], "energy": agent["energy"],
            "hunger": agent["hunger"], "thirst": agent["thirst"],
            "food": agent["food"], "water": agent["water"],
        }
        agent["hunger"] = min(100, agent["hunger"] + round(7 * config["need_intensity"]))
        agent["thirst"] = min(100, agent["thirst"] + round(9 * config["need_intensity"]))
        agent["energy"] = max(0, agent["energy"] - 2)
        tile = world["tiles"][agent["y"] * config["width"] + agent["x"]]
        goal, action, reason, target = _choose_action(world, agent, index)
        _execute(agent, tile, action, target)
        counts[action] += 1
        agent["goal"] = goal
        agent["last_action"] = action
        if agent["hunger"] >= 100 or agent["thirst"] >= 100 or agent["energy"] <= 0:
            agent["alive"] = False
            agent["last_action"] = "died"
            new_deaths += 1
        history = agent["history"]
        history.append({
            "tick": tick,
            "goal": goal,
            "action": action,
            "reason": reason,
            "before": before,
            "after": {
                "x": agent["x"], "y": agent["y"], "energy": agent["energy"],
                "hunger": agent["hunger"], "thirst": agent["thirst"],
                "food": agent["food"], "water": agent["water"],
                "alive": agent["alive"],
            },
        })
        if len(history) > HISTORY_LIMIT:
            del history[: len(history) - HISTORY_LIMIT]

    if new_deaths:
        world["events"].append({
            "tick": tick,
            "type": "deaths",
            "message": f"{new_deaths} agent{'s' if new_deaths != 1 else ''} died after unmet needs.",
        })
    previous = world["metrics"][-1]
    current = observe(world, counts)
    world["metrics"].append(current)
    if len(world["metrics"]) > METRIC_LIMIT:
        del world["metrics"][: len(world["metrics"]) - METRIC_LIMIT]
    if tick % 5 == 0:
        world["events"].append({
            "tick": tick,
            "type": "activity_summary",
            "message": (
                f"Agents performed {counts['move']} moves, {counts['forage']} forages "
                f"and {counts['collect_water']} water collections this tick."
            ),
        })
    previous_pressure = previous["stressed_agents"] >= max(1, math.ceil(previous["population"] * 0.2))
    current_pressure = current["stressed_agents"] >= max(1, math.ceil(current["population"] * 0.2))
    if current_pressure != previous_pressure:
        world["events"].append({
            "tick": tick,
            "type": "need_pressure" if current_pressure else "need_recovery",
            "message": (
                f"Need stress {'rose above' if current_pressure else 'fell below'} 20% of living agents "
                f"({current['stressed_agents']}/{current['population']})."
            ),
        })
    if len(world["events"]) > EVENT_LIMIT:
        del world["events"][: len(world["events"]) - EVENT_LIMIT]
    return current


def validate_state(world: dict) -> None:
    """Validate cross-entity invariants before persistence or restoration."""
    config = WorldConfig.from_dict(world["config"])
    if world["schema_version"] != SCHEMA_VERSION:
        raise ValueError("Unsupported state schema version.")
    if world["engine_version"] != ENGINE_VERSION or world["model_version"] != MODEL_VERSION:
        raise ValueError("Unsupported engine or model version.")
    if len(world["tiles"]) != config.width * config.height:
        raise ValueError("Tile count does not match world dimensions.")
    ids = set()
    for tile in world["tiles"]:
        if tile["food"] < 0 or tile["water"] < 0:
            raise ValueError("Resource stock cannot be negative.")
        if tile["food"] > tile["food_capacity"] or tile["water"] > tile["water_capacity"]:
            raise ValueError("Resource stock exceeds tile capacity.")
    for agent in world["agents"]:
        if agent["id"] in ids:
            raise ValueError("Agent IDs must be unique.")
        ids.add(agent["id"])
        x, y = agent["x"], agent["y"]
        if not 0 <= x < config.width or not 0 <= y < config.height:
            raise ValueError("Agent outside the world.")
        if world["tiles"][y * config.width + x]["biome"] == "sea":
            raise ValueError("Agent located at sea.")
        if agent["food"] < 0 or agent["water"] < 0:
            raise ValueError("Agent supplies cannot be negative.")
        if not all(0 <= agent[key] <= 100 for key in ("energy", "hunger", "thirst")):
            raise ValueError("Agent needs exceed allowed bounds.")
    if not world["metrics"] or world["metrics"][-1]["tick"] != world["tick"]:
        raise ValueError("Latest metric observation must match the world tick.")
    if world["metrics"][-1]["population"] != sum(agent["alive"] for agent in world["agents"]):
        raise ValueError("Population metric disagrees with agent state.")

