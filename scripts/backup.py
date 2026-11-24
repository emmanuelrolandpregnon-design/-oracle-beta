"""Create a consistent, verified local SQLite backup while ORACLE may be running."""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from pathlib import Path


def backup_database(source: Path, destination: Path) -> dict:
    if not source.is_file():
        raise FileNotFoundError(f"Database does not exist: {source}")
    if destination.exists():
        raise FileExistsError(f"Destination already exists: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        with sqlite3.connect(f"file:{source.resolve()}?mode=ro", uri=True) as from_db:
            with sqlite3.connect(destination) as to_db:
                from_db.backup(to_db)
                check = to_db.execute("PRAGMA integrity_check").fetchone()[0]
                if check != "ok":
                    raise RuntimeError(f"Backup integrity check failed: {check}")
                worlds = to_db.execute("SELECT COUNT(*) FROM worlds").fetchone()[0]
        digest = hashlib.sha256(destination.read_bytes()).hexdigest()
        return {
            "backup": str(destination),
            "bytes": destination.stat().st_size,
            "sha256": digest,
            "worlds": worlds,
            "integrity_check": "ok",
        }
    except Exception:
        destination.unlink(missing_ok=True)
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description="Backup the ORACLE local SQLite database.")
    parser.add_argument("--db", type=Path, default=Path(".oracle/oracle.db"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(backup_database(args.db, args.output), indent=2))


if __name__ == "__main__":
    main()

