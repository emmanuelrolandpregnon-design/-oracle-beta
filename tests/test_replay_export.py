"""Portable replay must contain real engine states and an HTML fallback."""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

from oracle_sim import WorldConfig, create_world, step_world
from scripts.export_replay import export


class ReplayExportTests(unittest.TestCase):
    def test_export_contains_exact_recorded_model_observations(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "replay.html"
            report = export(path)
            markup = path.read_text(encoding="utf-8")
            raw = re.search(
                r'<script type="application/json" id="oracle-data">(.*?)</script>',
                markup,
                re.DOTALL,
            )
            self.assertIsNotNone(raw)
            data = json.loads(raw.group(1))
            self.assertEqual(report["recorded_ticks"], 41)
            self.assertEqual(len(data["frames"]), 41)
            self.assertEqual(len(data["tiles"]), 48 * 32)
            self.assertEqual(markup.count('class="tile"'), 48 * 32)
            self.assertNotIn("__DATA__", markup)
            self.assertIn("ARCHIVE AUTONOME", markup)
            self.assertNotIn("fetch(", markup)

            config = WorldConfig.from_dict({
                "name": "Kestrel Basin", "template": "basin",
                "seed": 41027, "population": 120,
            })
            world = create_world(config, "check", "2026-01-01T00:00:00+00:00")
            for _ in range(18):
                step_world(world)
            self.assertEqual(data["frames"][18]["metric"], world["metrics"][-1])
            self.assertIn(f'{world["metrics"][-1]["food_stock"]:,}'.replace(",", " "), markup)


if __name__ == "__main__":
    unittest.main()

