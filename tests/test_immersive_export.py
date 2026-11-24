"""Immersive replay visuals must originate from reproducible engine state."""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

from oracle_sim import WorldConfig, create_world, step_world
from scripts.export_immersive import export


class ImmersiveExportTests(unittest.TestCase):
    def test_recorded_frames_match_engine_and_page_has_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "immersive.html"
            report = export(path)
            markup = path.read_text(encoding="utf-8")
            raw = re.search(
                r'<script type="application/json" id="oracle-data">(.*?)</script>',
                markup,
                re.DOTALL,
            )
            self.assertIsNotNone(raw)
            data = json.loads(raw.group(1))
            self.assertEqual(report["ticks"], 41)
            self.assertEqual(len(data["tiles"]), 48 * 32)
            self.assertEqual(len(data["agents"]), 120)
            self.assertEqual(markup.count('class="tile"'), 48 * 32)
            self.assertIn('id="fallback-map"', markup)
            self.assertIn('id="world-canvas"', markup)
            self.assertNotIn("fetch(", markup)
            self.assertNotIn("__DATA__", markup)

            config = WorldConfig.from_dict({
                "name": "Kestrel Basin",
                "template": "basin",
                "seed": 41027,
                "population": 120,
            })
            world = create_world(config, "verification", "2026-01-01T00:00:00+00:00")
            for _ in range(18):
                step_world(world)
            frame = data["frames"][18]
            self.assertEqual(frame["metric"], world["metrics"][-1])
            self.assertEqual(frame["food"], [tile["food"] for tile in world["tiles"]])
            self.assertEqual(frame["water"], [tile["water"] for tile in world["tiles"]])
            self.assertEqual(frame["agents"][0][0:2], [world["agents"][0]["x"], world["agents"][0]["y"]])


if __name__ == "__main__":
    unittest.main()

