"""Transactional local application service over the independent simulation core.

SQLite is the development persistence adapter. The production storage design is
documented separately; simulation behavior does not import or depend on SQLite.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from oracle_sim import ValidationError, WorldConfig, create_world, step_world, validate_state
from oracle_sim.config import ENGINE_VERSION


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _json(value: dict) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _sha(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class NotFoundError(LookupError):
    pass


class ConflictError(RuntimeError):
    pass


class IntegrityError(RuntimeError):
    pass


def public_world(world: dict) -> dict:
    """Return complete visible state without transferring per-agent audit histories."""
    return {
        **{key: value for key, value in world.items() if key != "agents"},
        "agents": [
            {key: value for key, value in agent.items() if key != "history"}
            for agent in world["agents"]
        ],
    }


def summary(world: dict) -> dict:
    return {
        "id": world["id"],
        "name": world["name"],
        "origin": world.get("origin", "user"),
        "template": world["config"]["template"],
        "seed": world["config"]["seed"],
        "tick": world["tick"],
        "status": world["status"],
        "speed": world["speed"],
        "created_at": world["created_at"],
        "latest_metrics": world["metrics"][-1],
    }


class WorldService:
    def __init__(
        self,
        database_path: str | Path,
        max_worlds: int | None = None,
        max_snapshots_per_world: int | None = None,
    ):
        if max_worlds is not None and max_worlds < 1:
            raise ValueError("max_worlds must be positive.")
        if max_snapshots_per_world is not None and max_snapshots_per_world < 1:
            raise ValueError("max_snapshots_per_world must be positive.")
        self.database_path = Path(database_path)
        self.max_worlds = max_worlds
        self.max_snapshots_per_world = max_snapshots_per_world
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._next_tick: dict[str, float] = {}
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.database_path, timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 15000")
        return conn

    def _initialize(self) -> None:
        with self._connect() as conn:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS worlds (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    state_json TEXT NOT NULL,
                    tick INTEGER NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('paused', 'running')),
                    revision INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_worlds_updated ON worlds(updated_at DESC);
                CREATE TABLE IF NOT EXISTS snapshots (
                    id TEXT PRIMARY KEY,
                    world_id TEXT NOT NULL REFERENCES worlds(id) ON DELETE CASCADE,
                    name TEXT NOT NULL,
                    tick INTEGER NOT NULL,
                    engine_version TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    state_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_snapshots_world_tick
                    ON snapshots(world_id, tick DESC);
                CREATE TABLE IF NOT EXISTS audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    world_id TEXT NOT NULL REFERENCES worlds(id) ON DELETE CASCADE,
                    operation TEXT NOT NULL,
                    tick INTEGER NOT NULL,
                    details_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_audit_world ON audit_log(world_id, id DESC);
            """)

    def check_health(self) -> None:
        with self._connect() as conn:
            conn.execute("SELECT 1").fetchone()

    def _load(self, conn: sqlite3.Connection, world_id: str) -> dict:
        row = conn.execute("SELECT state_json FROM worlds WHERE id = ?", (world_id,)).fetchone()
        if row is None:
            raise NotFoundError("World not found.")
        return json.loads(row["state_json"])

    def _audit(self, conn: sqlite3.Connection, world_id: str, operation: str, tick: int, details: dict | None = None) -> None:
        conn.execute(
            "INSERT INTO audit_log(world_id, operation, tick, details_json, created_at) VALUES (?, ?, ?, ?, ?)",
            (world_id, operation, tick, _json(details or {}), now_iso()),
        )

    def _write(self, conn: sqlite3.Connection, world: dict) -> None:
        conn.execute(
            "UPDATE worlds SET state_json = ?, tick = ?, status = ?, revision = revision + 1, updated_at = ? WHERE id = ?",
            (_json(world), world["tick"], world["status"], now_iso(), world["id"]),
        )

    def _mutate(self, world_id: str, operation: str, fn: Callable[[dict], dict | None], details: dict | None = None) -> dict:
        with self._lock, self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            world = self._load(conn, world_id)
            fn(world)
            validate_state(world)
            self._write(conn, world)
            if operation != "automatic_tick":
                self._audit(conn, world_id, operation, world["tick"], details)
            conn.commit()
            return world

    def create_world(self, payload: dict, origin: str = "user") -> dict:
        config = WorldConfig.from_dict(payload)
        if config.population > 500:
            raise ValidationError(
                "Interactive worlds currently support at most 500 agents.",
                "population",
            )
        world_id = str(uuid.uuid4())
        world = create_world(config, world_id, now_iso())
        world["origin"] = origin
        with self._lock, self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if self.max_worlds is not None:
                count = conn.execute("SELECT COUNT(*) FROM worlds").fetchone()[0]
                if count >= self.max_worlds:
                    raise ConflictError(f"Beta limit reached: at most {self.max_worlds} worlds.")
            conn.execute(
                "INSERT INTO worlds(id, name, state_json, tick, status, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (world_id, config.name, _json(world), 0, "paused", world["created_at"], world["created_at"]),
            )
            self._audit(conn, world_id, "create_world", 0, {"origin": origin})
            conn.commit()
        return public_world(world)

    def ensure_example_world(self) -> None:
        with self._lock, self._connect() as conn:
            count = conn.execute("SELECT COUNT(*) FROM worlds").fetchone()[0]
        if count:
            return
        world = self.create_world({
            "name": "Kestrel Basin",
            "template": "basin",
            "seed": 41027,
            "population": 120,
        }, origin="example")
        self.step(world["id"], ticks=18)
        self.create_snapshot(world["id"], "Example baseline · tick 18")

    def list_worlds(self) -> list[dict]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT state_json FROM worlds ORDER BY updated_at DESC").fetchall()
        return [summary(json.loads(row["state_json"])) for row in rows]

    def get_world(self, world_id: str) -> dict:
        with self._lock, self._connect() as conn:
            return public_world(self._load(conn, world_id))

    def get_full_world(self, world_id: str) -> dict:
        with self._lock, self._connect() as conn:
            return self._load(conn, world_id)

    def set_status(self, world_id: str, status: str) -> dict:
        if status not in ("paused", "running"):
            raise ValueError("Invalid simulation status.")

        def change(world: dict) -> None:
            if world["status"] == status:
                return
            world["status"] = status
            world["events"].append({
                "tick": world["tick"], "type": "control",
                "message": "Simulation resumed." if status == "running" else "Simulation paused.",
            })
            del world["events"][:-200]

        world = self._mutate(world_id, "set_status", change, {"status": status})
        self._next_tick.pop(world_id, None)
        return public_world(world)

    def set_speed(self, world_id: str, speed: float) -> dict:
        if isinstance(speed, bool) or speed not in (0.5, 1.0, 2.0, 4.0, 8.0):
            raise ValueError("Speed must be 0.5, 1, 2, 4 or 8 ticks per second.")
        world = self._mutate(
            world_id, "set_speed", lambda state: state.update(speed=float(speed)),
            {"ticks_per_second": speed},
        )
        self._next_tick.pop(world_id, None)
        return public_world(world)

    def step(self, world_id: str, ticks: int = 1, automatic: bool = False) -> dict:
        if isinstance(ticks, bool) or not isinstance(ticks, int) or not 1 <= ticks <= 20:
            raise ValueError("ticks must be an integer from 1 to 20.")

        def advance(world: dict) -> None:
            if not automatic and world["status"] != "paused":
                raise ConflictError("Pause the simulation before stepping manually.")
            if automatic and world["status"] != "running":
                raise ConflictError("Simulation is no longer running.")
            for _ in range(ticks):
                step_world(world)

        world = self._mutate(world_id, "automatic_tick" if automatic else "manual_step", advance, {"ticks": ticks})
        return public_world(world)

    def list_agents(self, world_id: str, limit: int = 50, offset: int = 0, query: str = "") -> dict:
        if not 1 <= limit <= 100 or offset < 0:
            raise ValueError("Invalid agent pagination.")
        world = self.get_full_world(world_id)
        query = query.strip().lower()[:80]
        matching = [
            agent for agent in world["agents"]
            if query in agent["name"].lower() or query in agent["id"].lower()
        ]
        return {
            "total": len(matching),
            "limit": limit,
            "offset": offset,
            "items": [
                {key: value for key, value in agent.items() if key != "history"}
                for agent in matching[offset:offset + limit]
            ],
        }

    def get_agent(self, world_id: str, agent_id: str) -> dict:
        world = self.get_full_world(world_id)
        for agent in world["agents"]:
            if agent["id"] == agent_id:
                return agent
        raise NotFoundError("Agent not found in this world.")

    def list_snapshots(self, world_id: str) -> list[dict]:
        self.get_world(world_id)
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT id, name, tick, engine_version, content_hash, created_at FROM snapshots WHERE world_id = ? ORDER BY created_at DESC, rowid DESC",
                (world_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def _insert_snapshot(self, conn: sqlite3.Connection, world: dict, name: str) -> dict:
        snapshot_id = str(uuid.uuid4())
        state_json = _json(world)
        created_at = now_iso()
        digest = _sha(state_json)
        conn.execute(
            "INSERT INTO snapshots(id, world_id, name, tick, engine_version, content_hash, state_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (snapshot_id, world["id"], name, world["tick"], ENGINE_VERSION, digest, state_json, created_at),
        )
        return {
            "id": snapshot_id, "world_id": world["id"], "name": name,
            "tick": world["tick"], "engine_version": ENGINE_VERSION,
            "content_hash": digest, "created_at": created_at,
        }

    def create_snapshot(self, world_id: str, name: str) -> dict:
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 60:
            raise ValueError("Snapshot name must contain 1 to 60 characters.")
        name = name.strip()
        if any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in name):
            raise ValueError("Snapshot name contains a control character.")
        with self._lock, self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            world = self._load(conn, world_id)
            validate_state(world)
            self._check_snapshot_capacity(conn, world_id)
            snapshot = self._insert_snapshot(conn, world, name)
            self._audit(conn, world_id, "create_snapshot", world["tick"], {"snapshot_id": snapshot["id"]})
            conn.commit()
        return snapshot

    def restore_snapshot(self, world_id: str, snapshot_id: str) -> dict:
        with self._lock, self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            current = self._load(conn, world_id)
            row = conn.execute(
                "SELECT * FROM snapshots WHERE id = ? AND world_id = ?",
                (snapshot_id, world_id),
            ).fetchone()
            if row is None:
                raise NotFoundError("Snapshot not found in this world.")
            if _sha(row["state_json"]) != row["content_hash"]:
                raise IntegrityError("Snapshot checksum does not match stored state.")
            restored = json.loads(row["state_json"])
            validate_state(restored)
            if restored["id"] != world_id:
                raise IntegrityError("Snapshot belongs to another world.")
            self._check_snapshot_capacity(conn, world_id)
            safety = self._insert_snapshot(conn, current, f"Before restore · tick {current['tick']}")
            restored["status"] = "paused"
            self._write(conn, restored)
            self._audit(
                conn, world_id, "restore_snapshot", restored["tick"],
                {"snapshot_id": snapshot_id, "safety_snapshot_id": safety["id"]},
            )
            conn.commit()
        self._next_tick.pop(world_id, None)
        return public_world(restored)

    def _check_snapshot_capacity(self, conn: sqlite3.Connection, world_id: str) -> None:
        if self.max_snapshots_per_world is None:
            return
        count = conn.execute("SELECT COUNT(*) FROM snapshots WHERE world_id = ?", (world_id,)).fetchone()[0]
        if count >= self.max_snapshots_per_world:
            raise ConflictError(
                f"Beta limit reached: at most {self.max_snapshots_per_world} checkpoints per world."
            )

    def get_audit(self, world_id: str, limit: int = 50) -> list[dict]:
        self.get_world(world_id)
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT id, operation, tick, details_json, created_at FROM audit_log WHERE world_id = ? ORDER BY id DESC LIMIT ?",
                (world_id, max(1, min(200, limit))),
            ).fetchall()
        return [{
            "id": row["id"], "operation": row["operation"], "tick": row["tick"],
            "details": json.loads(row["details_json"]), "created_at": row["created_at"],
        } for row in rows]

    def automatic_ticks(self) -> None:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT id, state_json FROM worlds WHERE status = 'running'").fetchall()
        now = time.monotonic()
        for row in rows:
            world_id = row["id"]
            speed = float(json.loads(row["state_json"])["speed"])
            due = self._next_tick.get(world_id, now)
            if now >= due:
                try:
                    self.step(world_id, automatic=True)
                except (ConflictError, NotFoundError):
                    self._next_tick.pop(world_id, None)
                    continue
                self._next_tick[world_id] = now + 1.0 / speed

