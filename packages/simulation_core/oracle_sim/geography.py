"""Seeded 2D geography and resource stock generation."""

from __future__ import annotations

import math
import random

from .config import WorldConfig


def _noise(x: float, y: float, seed: int) -> float:
    """Smooth, bounded noise; independent from the simulation tick RNG."""
    phase = seed * 0.000271
    return (
        0.52 * math.sin(x * 0.23 + phase) * math.cos(y * 0.19 - phase * 1.7)
        + 0.27 * math.sin(x * 0.43 - y * 0.17 + phase * 2.8)
        + 0.15 * math.cos(x * 0.12 + y * 0.38 + phase * 1.2)
    )


def generate_tiles(config: WorldConfig) -> list[dict]:
    rng = random.Random(config.seed ^ 0x5A17)
    tiles: list[dict] = []
    w, h = config.width, config.height
    for y in range(h):
        for x in range(w):
            nx = (x - w / 2) / (w / 2)
            ny = (y - h / 2) / (h / 2)
            rough = _noise(x, y, config.seed)
            if config.template == "island":
                shape = 1.08 - (nx / 0.83) ** 2 - (ny / 0.82) ** 2 + rough * 0.29
                land = shape > 0.10
            elif config.template == "basin":
                shape = 1.24 - (nx / 1.04) ** 2 - (ny / 0.94) ** 2 + rough * 0.32
                land = shape > -0.03
            else:
                shape = (
                    0.65 - (nx / 1.05) ** 2 - (ny / 1.02) ** 2
                    + rough * 0.70 + 0.16 * math.sin(x * 0.61)
                )
                land = shape > 0.05

            if not land:
                tiles.append({
                    "x": x, "y": y, "biome": "sea", "elevation": 0,
                    "food": 0, "food_capacity": 0, "water": 0, "water_capacity": 0,
                })
                continue

            elevation = max(1, min(100, int(18 + shape * 43 + rough * 17)))
            river_x = w * 0.48 + math.sin(y * 0.31 + config.seed * 0.001) * (w * 0.08)
            river = config.template == "basin" and abs(x - river_x) < 1.25 and elevation < 75
            moisture = max(
                0.0,
                min(
                    1.0,
                    0.55 + 0.31 * _noise(x + 17, y - 9, config.seed + 11)
                    - (0.16 if config.template == "frontier" else 0.0)
                    + (0.42 if river else 0.0),
                ),
            )
            if elevation >= 77:
                biome = "mountain"
            elif elevation >= 64:
                biome = "highland"
            elif river:
                biome = "river"
            elif moisture >= 0.67:
                biome = "forest"
            elif moisture < 0.33:
                biome = "dryland"
            else:
                biome = "grassland"
            base_food = {
                "mountain": 1, "highland": 4, "river": 11,
                "forest": 12, "dryland": 3, "grassland": 8,
            }[biome]
            base_water = {
                "mountain": 2, "highland": 4, "river": 17,
                "forest": 8, "dryland": 2, "grassland": 6,
            }[biome]
            food_capacity = max(1, round(base_food * config.fertility))
            water_capacity = max(1, round(base_water * config.water_abundance))
            tiles.append({
                "x": x,
                "y": y,
                "biome": biome,
                "elevation": elevation,
                "food_capacity": food_capacity,
                "water_capacity": water_capacity,
                "food": max(0, food_capacity - rng.randrange(max(1, food_capacity // 3 + 1))),
                "water": max(0, water_capacity - rng.randrange(max(1, water_capacity // 3 + 1))),
            })
    return tiles


def generate_settlements(config: WorldConfig, tiles: list[dict]) -> list[dict]:
    candidates = [
        tile for tile in tiles if tile["biome"] not in ("sea", "mountain")
    ]
    candidates.sort(
        key=lambda tile: (
            tile["food_capacity"] + tile["water_capacity"] * 1.2
            + 3 * _noise(tile["x"], tile["y"], config.seed + 29)
        ),
        reverse=True,
    )
    names = ["Northreach", "Meridian", "Sable Point"]
    chosen: list[dict] = []
    minimum_distance = min(config.width, config.height) * 0.28
    for candidate in candidates:
        if all(
            math.hypot(candidate["x"] - old["x"], candidate["y"] - old["y"])
            >= minimum_distance
            for old in chosen
        ):
            chosen.append({
                "id": f"st-{len(chosen) + 1}",
                "name": names[len(chosen)],
                "x": candidate["x"],
                "y": candidate["y"],
            })
            if len(chosen) == 3:
                break
    if not chosen:
        raise RuntimeError("Generated world has no habitable land.")
    return chosen

