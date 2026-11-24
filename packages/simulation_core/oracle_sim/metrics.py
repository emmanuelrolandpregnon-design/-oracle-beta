"""Metric definitions and observations for the survival grid model."""

from __future__ import annotations


def metric_definitions() -> list[dict]:
    return [
        {"key": "population", "label": "Living population", "unit": "agents", "definition": "Count of living individuals at the end of the tick."},
        {"key": "food_stock", "label": "Food stock", "unit": "resource units", "definition": "Sum of food units available on all land tiles at the end of the tick."},
        {"key": "water_stock", "label": "Water stock", "unit": "resource units", "definition": "Sum of freshwater units available on all land tiles at the end of the tick."},
        {"key": "mean_energy", "label": "Mean energy", "unit": "energy points", "definition": "Arithmetic mean of energy over living agents, on a 0–100 model scale."},
        {"key": "stressed_agents", "label": "Agents under need stress", "unit": "agents", "definition": "Living agents whose hunger or thirst is at least 70 model points."},
        {"key": "moves", "label": "Movements", "unit": "actions per tick", "definition": "Count of move actions executed during this tick."},
        {"key": "forages", "label": "Foraging actions", "unit": "actions per tick", "definition": "Count of forage actions executed during this tick."},
        {"key": "water_collections", "label": "Water collections", "unit": "actions per tick", "definition": "Count of collect_water actions executed during this tick."},
    ]


def observe(world: dict, action_counts: dict[str, int] | None = None) -> dict:
    living = [agent for agent in world["agents"] if agent["alive"]]
    counts = action_counts or {}
    return {
        "tick": world["tick"],
        "population": len(living),
        "food_stock": sum(tile["food"] for tile in world["tiles"]),
        "water_stock": sum(tile["water"] for tile in world["tiles"]),
        "mean_energy": round(sum(agent["energy"] for agent in living) / len(living), 2) if living else 0.0,
        "stressed_agents": sum(
            agent["hunger"] >= 70 or agent["thirst"] >= 70 for agent in living
        ),
        "moves": counts.get("move", 0),
        "forages": counts.get("forage", 0),
        "water_collections": counts.get("collect_water", 0),
    }

