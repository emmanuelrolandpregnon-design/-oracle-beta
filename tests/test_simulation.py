"""Behavioral and reproducibility checks for the first model."""

from __future__ import annotations

import json
import unittest

from oracle_sim import TEMPLATES, WorldConfig, create_world, step_world, validate_state

CREATED = "2026-01-01T00:00:00+00:00"


def make_world(template: str = "basin", seed: int = 42, population: int = 40) -> dict:
    config = WorldConfig.from_dict({
        "name": "Test World", "template": template, "seed": seed, "population": population,
    })
    return create_world(config, "world-test", CREATED)


class SimulationTests(unittest.TestCase):
    def test_same_configuration_and_seed_replay_exactly(self) -> None:
        left = make_world(seed=2026)
        right = make_world(seed=2026)
        for _ in range(60):
            step_world(left)
            step_world(right)
        self.assertEqual(json.dumps(left, sort_keys=True), json.dumps(right, sort_keys=True))
        validate_state(left)
        self.assertEqual(left["tick"], 60)
        self.assertEqual(left["metrics"][-1]["tick"], 60)
        self.assertGreater(sum(len(agent["history"]) for agent in left["agents"]), 0)

    def test_templates_change_real_geography_and_resource_capacity(self) -> None:
        island = make_world("island")
        basin = make_world("basin")
        frontier = make_world("frontier")
        land_counts = [
            sum(tile["biome"] != "sea" for tile in world["tiles"])
            for world in (island, basin, frontier)
        ]
        self.assertEqual(len(set(land_counts)), 3)
        capacities = [
            sum(tile["water_capacity"] for tile in world["tiles"])
            for world in (island, basin, frontier)
        ]
        self.assertGreater(capacities[1], capacities[2])
        self.assertEqual(len(TEMPLATES), 3)

    def test_collection_changes_tile_and_agent_with_a_recorded_reason(self) -> None:
        world = make_world(population=10)
        first = world["agents"][0]
        occupied = {(agent["x"], agent["y"]) for agent in world["agents"][1:]}
        tile = next(
            tile for tile in world["tiles"]
            if tile["biome"] != "sea" and tile["water_capacity"] >= 2
            and (tile["x"], tile["y"]) not in occupied
        )
        first["x"], first["y"] = tile["x"], tile["y"]
        first["water"] = 0
        first["thirst"] = 50
        tile["water"] = tile["water_capacity"]
        before_stock = tile["water"]
        step_world(world)
        self.assertEqual(first["last_action"], "collect_water")
        self.assertEqual(first["water"], 1)
        self.assertEqual(tile["water"], before_stock - 1)
        record = first["history"][-1]
        self.assertEqual(record["action"], "collect_water")
        self.assertEqual(record["before"]["water"], 0)
        self.assertEqual(record["after"]["water"], 1)
        self.assertIn("local water", record["reason"])
        validate_state(world)

    def test_resource_and_history_bounds_under_scarcity(self) -> None:
        world = make_world("frontier", seed=41027, population=100)
        for _ in range(90):
            step_world(world)
        validate_state(world)
        self.assertTrue(all(tile["food"] >= 0 and tile["water"] >= 0 for tile in world["tiles"]))
        self.assertTrue(all(len(agent["history"]) <= 64 for agent in world["agents"]))
        self.assertEqual(world["metrics"][-1]["population"], sum(agent["alive"] for agent in world["agents"]))
        self.assertLessEqual(len(world["events"]), 200)

    def test_seed_sweep_preserves_state_invariants(self) -> None:
        for template in TEMPLATES:
            for seed in (1, 37, 41027, 812311, 2_147_483_647):
                with self.subTest(template=template, seed=seed):
                    world = make_world(template, seed=seed, population=24)
                    for _ in range(25):
                        step_world(world)
                    validate_state(world)
                    self.assertEqual(world["metrics"][-1]["tick"], 25)

    def test_invalid_configuration_is_rejected(self) -> None:
        for payload in (
            {"name": "x", "template": "basin"},
            {"name": "Valid", "template": "unknown"},
            {"name": "Valid", "template": []},
            {"name": "Valid", "template": "basin", "seed": True},
            {"name": "Bad\ud800", "template": "basin"},
            {"name": "Valid", "template": "basin", "population": 100_001},
            {"name": "Valid", "template": "basin", "extra": "field"},
        ):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                WorldConfig.from_dict(payload)


if __name__ == "__main__":
    unittest.main()

