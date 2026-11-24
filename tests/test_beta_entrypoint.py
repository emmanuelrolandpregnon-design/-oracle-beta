"""Exercise the deployment entrypoint with an isolated, persistent demo database."""

from __future__ import annotations

import base64
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class BetaEntrypointTests(unittest.TestCase):
    def test_startup_fails_without_secret_or_persistent_railway_volume(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "beta.db"
            environment = {**os.environ, "ORACLE_DB": str(database), "PORT": str(free_port())}
            environment.pop("ORACLE_BETA_PASSWORD", None)
            environment.pop("RAILWAY_PROJECT_ID", None)
            missing_secret = subprocess.run(
                [sys.executable, "scripts/run_beta.py"],
                cwd=ROOT, env=environment, capture_output=True, text=True, timeout=5,
            )
            self.assertNotEqual(missing_secret.returncode, 0)
            self.assertIn("Beta access requires", missing_secret.stderr)
            self.assertFalse(database.exists())

            environment["ORACLE_BETA_USERNAME"] = "tester"
            environment["ORACLE_BETA_PASSWORD"] = "too-short"
            weak_secret = subprocess.run(
                [sys.executable, "scripts/run_beta.py"],
                cwd=ROOT, env=environment, capture_output=True, text=True, timeout=5,
            )
            self.assertNotEqual(weak_secret.returncode, 0)
            self.assertIn("at least 24 characters", weak_secret.stderr)
            self.assertFalse(database.exists())

            environment.update({
                "RAILWAY_PROJECT_ID": "local-test",
                "ORACLE_BETA_USERNAME": "tester",
                "ORACLE_BETA_PASSWORD": "local-test-password-123456",
            })
            missing_volume = subprocess.run(
                [sys.executable, "scripts/run_beta.py"],
                cwd=ROOT, env=environment, capture_output=True, text=True, timeout=5,
            )
            self.assertNotEqual(missing_volume.returncode, 0)
            self.assertIn("Attach a persistent Railway volume", missing_volume.stderr)
            self.assertFalse(database.exists())

    def test_invited_workflow_and_restart_use_only_the_demo_database(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "beta.db"
            port = free_port()
            environment = {
                **os.environ,
                "PORT": str(port),
                "ORACLE_DB": str(database),
                "ORACLE_BETA_USERNAME": "tester",
                "ORACLE_BETA_PASSWORD": "local-test-password-123456",
            }
            environment.pop("RAILWAY_PROJECT_ID", None)
            authorization = "Basic " + base64.b64encode(
                b"tester:local-test-password-123456"
            ).decode("ascii")
            base = f"http://127.0.0.1:{port}"

            def start() -> subprocess.Popen:
                process = subprocess.Popen(
                    [sys.executable, "scripts/run_beta.py"],
                    cwd=ROOT, env=environment,
                    stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                )
                deadline = time.monotonic() + 10
                while time.monotonic() < deadline:
                    if process.poll() is not None:
                        raise AssertionError(process.stderr.read().decode())
                    try:
                        with urllib.request.urlopen(base + "/health", timeout=0.5) as response:
                            self.assertEqual(json.load(response)["storage"], "ok")
                            return process
                    except urllib.error.URLError:
                        time.sleep(0.05)
                process.terminate()
                process.wait(timeout=5)
                raise AssertionError("Beta service did not become healthy.")

            def stop(process: subprocess.Popen) -> None:
                process.terminate()
                process.wait(timeout=5)
                process.stderr.close()

            def request(path: str, method: str = "GET", body: dict | None = None) -> tuple[int, dict]:
                data = json.dumps(body).encode() if body is not None else None
                req = urllib.request.Request(
                    base + path, data=data, method=method,
                    headers={"Authorization": authorization, "Content-Type": "application/json"},
                )
                with urllib.request.urlopen(req, timeout=5) as response:
                    return response.status, json.load(response)

            process = start()
            try:
                with self.assertRaises(urllib.error.HTTPError) as denied:
                    urllib.request.urlopen(base + "/api/v1/worlds", timeout=5)
                self.assertEqual(denied.exception.code, 401)
                status, meta = request("/api/v1/meta")
                self.assertEqual(status, 200)
                self.assertEqual(meta["deployment"], "invited_beta")
                for page, expected in (("/", b"ORACLE"), ("/immersive", b"KESTREL")):
                    page_request = urllib.request.Request(
                        base + page, headers={"Authorization": authorization},
                    )
                    with urllib.request.urlopen(page_request, timeout=5) as response:
                        self.assertEqual(response.status, 200)
                        self.assertIn(expected, response.read())
                self.assertEqual(len(request("/api/v1/worlds")[1]["items"]), 1)
                status, world = request("/api/v1/worlds", "POST", {
                    "name": "Invited Test", "template": "island",
                    "population": 12, "seed": 42,
                })
                self.assertEqual(status, 201)
                world_id = world["id"]
                status, advanced = request(f"/api/v1/worlds/{world_id}/step", "POST", {"ticks": 2})
                self.assertEqual(status, 200)
                self.assertEqual(advanced["tick"], 2)
                status, snapshot = request(
                    f"/api/v1/worlds/{world_id}/snapshots", "POST", {"name": "Tick two"},
                )
                self.assertEqual(status, 201)
                self.assertEqual(snapshot["tick"], 2)
            finally:
                stop(process)

            self.assertTrue(database.is_file())
            process = start()
            try:
                worlds = request("/api/v1/worlds")[1]["items"]
                self.assertEqual(len(worlds), 2)
                self.assertEqual(request(f"/api/v1/worlds/{world_id}")[1]["tick"], 2)
                self.assertEqual(
                    request(f"/api/v1/worlds/{world_id}/snapshots")[1]["items"][0]["id"],
                    snapshot["id"],
                )
            finally:
                stop(process)


if __name__ == "__main__":
    unittest.main()
