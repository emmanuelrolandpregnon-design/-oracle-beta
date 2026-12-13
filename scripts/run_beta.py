"""Start the existing ORACLE HTTP service as an public Railway deployment.

Railway mounts one persistent volume at /data. The process starts as root only
long enough to make that volume writable, then runs the application as oracle.
No development database or uploaded file is copied into the image.
"""

from __future__ import annotations

import os
import pwd
import sys
from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    os.chdir(root)
    os.environ["PYTHONPATH"] = os.pathsep.join((
        str(root / "packages" / "simulation_core"),
        str(root),
        os.environ.get("PYTHONPATH", ""),
    ))
    os.environ["ORACLE_BETA_AUTH_REQUIRED"] = "0"

    port = os.environ.get("PORT", "8000")
    if not port.isdecimal() or not 1 <= int(port) <= 65535:
        raise SystemExit("PORT must be an integer from 1 to 65535.")

    database = Path(os.environ.get("ORACLE_DB", "/data/oracle.db")).resolve()
    if os.environ.get("RAILWAY_PROJECT_ID"):
        if os.environ.get("RAILWAY_VOLUME_MOUNT_PATH") != "/data" or database != Path("/data/oracle.db"):
            raise SystemExit("Attach a persistent Railway volume at /data for the beta database.")

    database.parent.mkdir(parents=True, exist_ok=True)
    if os.geteuid() == 0:
        account = pwd.getpwnam("oracle")
        for path in (database.parent, database, database.with_name(database.name + "-shm"),
                     database.with_name(database.name + "-wal")):
            if path.exists():
                os.chown(path, account.pw_uid, account.pw_gid)
        os.setgroups([])
        os.setgid(account.pw_gid)
        os.setuid(account.pw_uid)

    os.execv(
        sys.executable,
        [
            sys.executable, "-m", "apps.api.server",
            "--host", "0.0.0.0", "--port", port,
            "--db", str(database), "--example",
        ],
    )


if __name__ == "__main__":
    main()
