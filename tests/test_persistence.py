"""Persistence, snapshot integrity, and local worker scheduling."""

from __future__ import annotations

import sqlite3
import tempfile
import time
import unittest
from pathlib import Path

from apps.api.service import ConflictError, IntegrityError, WorldService
from scripts.backup import backup_database


class PersistenceTests(unittest.TestCase):
    def test_example_seed_is_real_and_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            service = WorldService(Path(directory) / "oracle.db")
            service.ensure_example_world()
            worlds = service.list_worlds()
            self.assertEqual(len(worlds), 1)
            self.assertEqual(worlds[0]["tick"], 18)
            self.assertEqual(worlds[0]["origin"], "example")
            self.assertEqual(len(service.list_snapshots(worlds[0]["id"])), 1)
            service.ensure_example_world()
            self.assertEqual(len(service.list_worlds()), 1)

    def test_online_backup_is_consistent_and_restorable(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "oracle.db"
            backup = Path(directory) / "backups" / "point-in-time.db"
            service = WorldService(db)
            world = service.create_world({
                "name": "Backup World", "template": "basin",
                "seed": 13, "population": 20,
            })
            service.step(world["id"], 3)
            report = backup_database(db, backup)
            self.assertEqual(report["integrity_check"], "ok")
            self.assertEqual(report["worlds"], 1)
            self.assertEqual(WorldService(backup).get_world(world["id"])["tick"], 3)
            with self.assertRaises(FileExistsError):
                backup_database(db, backup)

    def test_state_survives_service_restart_and_snapshot_checksum_is_enforced(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "oracle.db"
            service = WorldService(db)
            created = service.create_world({
                "name": "Persisted World", "template": "island",
                "seed": 931, "population": 20,
            })
            world_id = created["id"]
            service.step(world_id, 5)
            snapshot = service.create_snapshot(world_id, "Tick five")
            service.step(world_id, 3)
            future = service.get_full_world(world_id)

            restarted = WorldService(db)
            self.assertEqual(restarted.get_world(world_id)["tick"], 8)
            restored = restarted.restore_snapshot(world_id, snapshot["id"])
            self.assertEqual(restored["tick"], 5)
            self.assertEqual(restored["metrics"][-1]["tick"], 5)
            self.assertEqual(len(restarted.list_snapshots(world_id)), 2)

            with sqlite3.connect(db) as conn:
                conn.execute(
                    "UPDATE snapshots SET state_json = ? WHERE id = ?",
                    ('{"tampered":true}', snapshot["id"]),
                )
            with self.assertRaises(IntegrityError):
                restarted.restore_snapshot(world_id, snapshot["id"])
            self.assertEqual(restarted.get_world(world_id)["tick"], 5)
            restarted.step(world_id, 3)
            self.assertEqual(restarted.get_full_world(world_id), future)

    def test_automatic_tick_respects_running_status_and_speed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "oracle.db"
            service = WorldService(db)
            created = service.create_world({
                "name": "Worker World", "template": "basin",
                "seed": 99, "population": 20,
            })
            world_id = created["id"]
            service.set_status(world_id, "running")
            restarted = WorldService(db)
            restarted.automatic_ticks()
            self.assertEqual(restarted.get_world(world_id)["tick"], 1)
            restarted.automatic_ticks()
            self.assertEqual(restarted.get_world(world_id)["tick"], 1)
            time.sleep(0.52)
            restarted.automatic_ticks()
            self.assertEqual(restarted.get_world(world_id)["tick"], 2)
            restarted.set_status(world_id, "paused")
            restarted.automatic_ticks()
            self.assertEqual(restarted.get_world(world_id)["tick"], 2)

    def test_beta_limits_preserve_existing_world_and_checkpoint(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            service = WorldService(
                Path(directory) / "beta.db", max_worlds=1, max_snapshots_per_world=2,
            )
            world = service.create_world({
                "name": "Beta World", "template": "island",
                "seed": 34, "population": 10,
            })
            with self.assertRaises(ConflictError):
                service.create_world({
                    "name": "Overflow World", "template": "island",
                    "seed": 35, "population": 10,
                })
            baseline = service.create_snapshot(world["id"], "Baseline")
            service.step(world["id"], 2)
            later = service.create_snapshot(world["id"], "Later")
            with self.assertRaises(ConflictError):
                service.create_snapshot(world["id"], "Overflow")
            with self.assertRaises(ConflictError):
                service.restore_snapshot(world["id"], baseline["id"])
            self.assertEqual(service.get_world(world["id"])["tick"], 2)
            self.assertEqual(
                [item["id"] for item in service.list_snapshots(world["id"])],
                [later["id"], baseline["id"]],
            )


if __name__ == "__main__":
    unittest.main()

