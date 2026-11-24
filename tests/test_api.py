"""HTTP workflow tests: create, execute, inspect, checkpoint and restore."""

from __future__ import annotations

import base64
import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from apps.api.server import OracleHandler
from apps.api.service import WorldService


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.directory = tempfile.TemporaryDirectory()
        OracleHandler.service = WorldService(Path(cls.directory.name) / "test.db")
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), OracleHandler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)
        cls.directory.cleanup()

    def request(
        self,
        method: str,
        path: str,
        payload: dict | None = None,
        headers: dict[str, str] | None = None,
    ) -> tuple[int, dict]:
        data = json.dumps(payload or {}).encode() if method == "POST" else None
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=data,
            method=method,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read())

    def test_full_world_workflow(self) -> None:
        status, created = self.request("POST", "/api/v1/worlds", {
            "name": "Verification Basin", "template": "basin", "seed": 1771, "population": 24,
        })
        self.assertEqual(status, 201)
        self.assertEqual(created["tick"], 0)
        world_id = created["id"]
        base = f"/api/v1/worlds/{world_id}"

        status, stepped = self.request("POST", f"{base}/step", {"ticks": 4})
        self.assertEqual(status, 200)
        self.assertEqual(stepped["tick"], 4)
        self.assertEqual(len(stepped["metrics"]), 5)
        self.assertTrue(any(agent["last_action"] != "initialized" for agent in stepped["agents"]))

        agent_id = stepped["agents"][0]["id"]
        status, profile = self.request("GET", f"{base}/agents/{agent_id}")
        self.assertEqual(status, 200)
        self.assertEqual(len(profile["history"]), 4)
        self.assertIn("reason", profile["history"][-1])

        status, snapshot = self.request("POST", f"{base}/snapshots", {"name": "Evidence at four"})
        self.assertEqual(status, 201)
        self.assertEqual(snapshot["tick"], 4)

        self.request("POST", f"{base}/step", {"ticks": 3})
        status, restored = self.request("POST", f"{base}/snapshots/{snapshot['id']}/restore", {})
        self.assertEqual(status, 200)
        self.assertEqual(restored["tick"], 4)
        self.assertEqual(restored["status"], "paused")
        self.assertEqual(restored["metrics"], stepped["metrics"])

        status, snapshots = self.request("GET", f"{base}/snapshots")
        self.assertEqual(status, 200)
        self.assertEqual(len(snapshots["items"]), 2)  # safety checkpoint before restore
        status, running = self.request("POST", f"{base}/resume", {})
        self.assertEqual(status, 200)
        self.assertEqual(running["status"], "running")
        status, conflict = self.request("POST", f"{base}/step", {})
        self.assertEqual(status, 409)
        self.assertEqual(conflict["error"]["code"], "CONFLICT")
        status, paused = self.request("POST", f"{base}/pause", {})
        self.assertEqual(status, 200)
        self.assertEqual(paused["status"], "paused")

    def test_validation_and_world_isolation(self) -> None:
        status, invalid = self.request("POST", "/api/v1/worlds", {
            "name": "Invalid", "template": "basin", "population": 501,
        })
        self.assertEqual(status, 422)
        self.assertEqual(invalid["error"]["details"]["field"], "population")
        _, first = self.request("POST", "/api/v1/worlds", {
            "name": "First World", "template": "island", "seed": 10, "population": 10,
        })
        _, second = self.request("POST", "/api/v1/worlds", {
            "name": "Second World", "template": "frontier", "seed": 20, "population": 10,
        })
        status, extra = self.request("POST", f"/api/v1/worlds/{first['id']}/step", {"ticks": 1, "unknown": True})
        self.assertEqual(status, 422)
        self.assertEqual(extra["error"]["details"]["field"], "unknown")
        _, first_snapshot = self.request("POST", f"/api/v1/worlds/{first['id']}/snapshots", {"name": "First"})
        status, cross_world = self.request(
            "POST", f"/api/v1/worlds/{second['id']}/snapshots/{first_snapshot['id']}/restore", {},
        )
        self.assertEqual(status, 404)
        self.assertEqual(cross_world["error"]["code"], "NOT_FOUND")
        self.assertEqual(self.request("GET", f"/api/v1/worlds/{second['id']}")[1]["tick"], 0)
        status, missing = self.request("GET", "/api/v1/worlds/not-a-world")
        self.assertEqual(status, 404)
        self.assertEqual(missing["error"]["code"], "NOT_FOUND")

    def test_static_instrument_and_metadata_are_served(self) -> None:
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/", timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertIn(b"ORACLE", response.read())
            self.assertIn("default-src 'self'", response.headers["Content-Security-Policy"])
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/immersive", timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertIn(b"KESTREL", response.read())
            self.assertIn("sha256-", response.headers["Content-Security-Policy"])
            self.assertNotIn("unsafe-inline", response.headers["Content-Security-Policy"])
        status, meta = self.request("GET", "/api/v1/meta")
        self.assertEqual(status, 200)
        self.assertTrue(any(item["key"] == "food_stock" for item in meta["metric_definitions"]))
        status, openapi = self.request("GET", "/openapi.json")
        self.assertEqual(status, 200)
        self.assertIn("/api/v1/worlds/{world_id}/snapshots/{snapshot_id}/restore", openapi["paths"])

    def test_invited_beta_requires_credentials_for_pages_reads_and_mutations(self) -> None:
        password = "test-only-secret-123456789"
        credentials = base64.b64encode(f"tester:{password}".encode()).decode()
        with patch.dict(os.environ, {
            "ORACLE_BETA_AUTH_REQUIRED": "1",
            "ORACLE_BETA_USERNAME": "tester",
            "ORACLE_BETA_PASSWORD": password,
        }):
            status, health = self.request("GET", "/health")
            self.assertEqual(status, 200)
            self.assertEqual(health["storage"], "ok")
            for path in ("/", "/immersive", "/api/v1/meta", "/api/v1/worlds", "/openapi.json"):
                status, payload = self.request("GET", path)
                self.assertEqual(status, 401, path)
                self.assertEqual(payload["error"]["code"], "AUTH_REQUIRED")
            status, _ = self.request("POST", "/api/v1/worlds", {
                "name": "Unauthorized", "template": "island", "population": 10,
            })
            self.assertEqual(status, 401)
            status, meta = self.request("GET", "/api/v1/meta", headers={
                "Authorization": f"Basic {credentials}",
            })
            self.assertEqual(status, 200)
            self.assertIn("templates", meta)
            wrong_credentials = base64.b64encode(b"tester:wrong-password").decode()
            self.assertEqual(self.request("GET", "/api/v1/meta", headers={
                "Authorization": f"Basic {wrong_credentials}",
            })[0], 401)
            self.assertEqual(self.request("GET", "/api/v1/worlds")[0], 401)
            request = urllib.request.Request(f"http://127.0.0.1:{self.port}/")
            with self.assertRaises(urllib.error.HTTPError) as denied:
                urllib.request.urlopen(request, timeout=5)
            self.assertIn("Basic", denied.exception.headers["WWW-Authenticate"])


if __name__ == "__main__":
    unittest.main()

