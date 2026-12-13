"""Dependency-free HTTP adapter for the first runnable ORACLE slice."""

from __future__ import annotations

import argparse
import base64
import binascii
import hashlib
import hmac
import json
import logging
import os
import re
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from oracle_sim import TEMPLATES, ValidationError, metric_definitions
from oracle_sim.config import ENGINE_VERSION, MODEL_VERSION

from .openapi import spec
from .service import ConflictError, IntegrityError, NotFoundError, WorldService

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "apps" / "web"
LOGGER = logging.getLogger("oracle.api")


class OracleHandler(BaseHTTPRequestHandler):
    service: WorldService
    server_version = "ORACLE/0.1"

    def log_message(self, format: str, *args: object) -> None:
        LOGGER.info("%s %s", self.address_string(), format % args)

    def _headers(
        self,
        status: int,
        mime: str,
        length: int,
        csp: str | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header(
            "Content-Security-Policy",
            csp or (
                "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
                "connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'"
            ),
        )
        for name, value in (extra_headers or {}).items():
            self.send_header(name, value)
        self.end_headers()

    def _respond(self, status: int, payload: object, extra_headers: dict[str, str] | None = None) -> None:
        body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        self._headers(status, "application/json; charset=utf-8", len(body), extra_headers=extra_headers)
        self.wfile.write(body)

    def _error(self, status: int, code: str, message: str, details: dict | None = None) -> None:
        self._respond(status, {"error": {"code": code, "message": message, "details": details or {}}})

    def _authorized(self) -> bool:
        if os.getenv("ORACLE_BETA_AUTH_REQUIRED") != "1":
            return True
        username = os.getenv("ORACLE_BETA_USERNAME")
        password = os.getenv("ORACLE_BETA_PASSWORD")
        header = self.headers.get("Authorization", "")
        if not username or not password or len(header) > 1024 or header[:6].lower() != "basic ":
            return False
        try:
            supplied = base64.b64decode(header[6:], validate=True)
        except (ValueError, binascii.Error):
            return False
        supplied_user, separator, supplied_password = supplied.partition(b":")
        return bool(separator) and (
            hmac.compare_digest(supplied_user, username.encode("utf-8"))
            & hmac.compare_digest(supplied_password, password.encode("utf-8"))
        )

    def _require_auth(self) -> bool:
        if self._authorized():
            return True
        self._respond(
            401,
            {"error": {"code": "AUTH_REQUIRED", "message": "Beta access credentials are required.", "details": {}}},
            {"WWW-Authenticate": 'Basic realm="ORACLE beta", charset="UTF-8"'},
        )
        return False

    def _body(self) -> dict:
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            raise ValueError("Request body is required.")
        try:
            length = int(raw_length)
        except ValueError as exc:
            raise ValueError("Invalid Content-Length.") from exc
        if not 0 <= length <= 32_768:
            raise ValueError("Request body exceeds the 32 KB limit.")
        if not self.headers.get("Content-Type", "").startswith("application/json"):
            raise ValueError("Content-Type must be application/json.")
        try:
            data = json.loads(self.rfile.read(length))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise ValueError("Request body is not valid JSON.") from exc
        if not isinstance(data, dict):
            raise ValueError("Request body must be a JSON object.")
        return data

    @staticmethod
    def _fields(data: dict, allowed: set[str]) -> None:
        unknown = sorted(set(data) - allowed)
        if unknown:
            raise ValidationError(f"Unknown request field: {unknown[0]}", unknown[0])

    def _static(self, path: str) -> bool:
        if path in ("/", "/index.html", "/jeu-communes.html"):
            body = (ROOT / "jeu-communes.html").read_bytes()
            markup = body.decode("utf-8")
            # Remove a third-party browser challenge snippet accidentally bundled in the exported HTML.
            markup = re.sub(r"<script>\\(function\\(\\)\\{function c\\(\\)\\{var b=a\\.contentDocument[\\s\\S]*?</script>", "", markup, count=1)
            theme_style = """<style id="oracle-theme-css">
#oracle-theme-toggle{position:fixed;z-index:10000;top:calc(env(safe-area-inset-top) + 10px);right:12px;border:1px solid #9aa7a0;border-radius:999px;padding:9px 13px;background:#f8faf8;color:#17251f;font:600 12px/1.2 system-ui,-apple-system,sans-serif;box-shadow:0 5px 18px #0002;cursor:pointer}
html.oracle-dark{color-scheme:dark}
html.oracle-dark body{background:#101820!important;color:#e8eef0!important}
html.oracle-dark .identity,html.oracle-dark .sheet,html.oracle-dark .mayor-drawer,html.oracle-dark .feature-card,html.oracle-dark .summary,html.oracle-dark .dock,html.oracle-dark .position-readout,html.oracle-dark .mayor-bar,html.oracle-dark .mayor-toast{background:#182630!important;color:#e8eef0!important;border-color:#40515c!important}
html.oracle-dark .identity .place-sub,html.oracle-dark .muted,html.oracle-dark small{color:#aabac1!important}
html.oracle-dark .icon-button,html.oracle-dark .provenance-chip,html.oracle-dark .map-tag,html.oracle-dark .map-tools-toggle,html.oracle-dark .mayor-bar-button,html.oracle-dark .mayor-category-chip{background:#243742!important;color:#e8eef0!important;border-color:#526773!important}
html.oracle-dark input,html.oracle-dark select,html.oracle-dark textarea{background:#101820!important;color:#e8eef0!important;border-color:#526773!important}
html.oracle-dark .maplibregl-ctrl-group,html.oracle-dark .maplibregl-popup-content{background:#e8eef0;color:#17212a}
html.oracle-dark #oracle-theme-toggle{background:#243742;color:#f4f7f8;border-color:#607581}
</style>"""
            theme_script = """<button id="oracle-theme-toggle" type="button" aria-label="Activer le mode sombre">☾ Mode sombre</button>
<script id="oracle-theme-script">(()=>{const k="oracle-theme",r=document.documentElement,b=document.getElementById("oracle-theme-toggle");const apply=m=>{r.classList.toggle("oracle-dark",m==="dark");b.textContent=m==="dark"?"☀ Mode clair":"☾ Mode sombre";b.setAttribute("aria-label",m==="dark"?"Activer le mode clair":"Activer le mode sombre")};let m="light";try{m=localStorage.getItem(k)||"light"}catch(e){}apply(m);b.addEventListener("click",()=>{m=r.classList.contains("oracle-dark")?"light":"dark";apply(m);try{localStorage.setItem(k,m)}catch(e){}})})();</script>"""
            markup = markup.replace("</head>", theme_style + "</head>")
            markup = markup.replace("</body>", theme_script + "</body>")
            body = markup.encode("utf-8")
            def digest(value: str) -> str:
                encoded = base64.b64encode(hashlib.sha256(value.encode("utf-8")).digest()).decode("ascii")
                return f"'sha256-{encoded}'"
            script_hashes = " ".join(
                digest(value) for value in re.findall(
                    r"<script(?![^>]*type=['\\\"](?:application/json|text/plain))[^>]*>(.*?)</script>",
                    markup, re.DOTALL
                )
            )
            style_hashes = " ".join(
                digest(value) for value in re.findall(r"<style[^>]*>(.*?)</style>", markup, re.DOTALL)
            )
            csp = (
                f"default-src 'self'; script-src 'self' {script_hashes}; style-src 'self' 'unsafe-inline' {style_hashes}; "
                "img-src 'self' data: blob: https:; connect-src 'self' https://*.openstreetmap.org https://*.tile.openstreetmap.org https://*.cartocdn.com; "
                "font-src 'self' data:; object-src 'none'; base-uri 'self'; form-action 'self'"
            )
            self._headers(200, "text/html; charset=utf-8", len(body), csp)
            self.wfile.write(body)
            return True
        if path in ("/immersive", "/immersive.html") or (
            path == "/" and os.getenv("ORACLE_IMMERSIVE_DEFAULT") == "1"
        ):
            body = (ROOT / "ORACLE_Immersif.html").read_bytes()
            markup = body.decode("utf-8")
            def digest(value: str) -> str:
                encoded = base64.b64encode(hashlib.sha256(value.encode("utf-8")).digest()).decode("ascii")
                return f"'sha256-{encoded}'"
            script_hashes = " ".join(digest(value) for value in re.findall(r"<script[^>]*>(.*?)</script>", markup, re.DOTALL))
            style_hashes = " ".join(digest(value) for value in re.findall(r"<style[^>]*>(.*?)</style>", markup, re.DOTALL))
            csp = (
                f"default-src 'self'; script-src 'self' {script_hashes}; style-src 'self' {style_hashes}; "
                "img-src 'self' data:; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'"
            )
            self._headers(200, "text/html; charset=utf-8", len(body), csp)
            self.wfile.write(body)
            return True
        files = {
            "/": ("index.html", "text/html; charset=utf-8"),
            "/index.html": ("index.html", "text/html; charset=utf-8"),
            "/app.js": ("app.js", "text/javascript; charset=utf-8"),
            "/styles.css": ("styles.css", "text/css; charset=utf-8"),
            "/favicon.svg": ("favicon.svg", "image/svg+xml"),
        }
        if path not in files:
            return False
        filename, mime = files[path]
        body = (WEB / filename).read_bytes()
        self._headers(200, mime, len(body))
        self.wfile.write(body)
        return True

    def do_GET(self) -> None:
        parsed = urlsplit(self.path)
        path = parsed.path
        if path != "/health" and not self._require_auth():
            return
        if self._static(path):
            return
        try:
            if path == "/health":
                self.service.check_health()
                self._respond(200, {"status": "ok", "storage": "ok", "engine_version": ENGINE_VERSION})
                return
            if path == "/openapi.json":
                self._respond(200, spec())
                return
            if path == "/api/v1/meta":
                self._respond(200, {
                    "engine_version": ENGINE_VERSION,
                    "model_version": MODEL_VERSION,
                    "templates": TEMPLATES,
                    "metric_definitions": metric_definitions(),
                    "capabilities": ["world_generation", "agent_policy", "manual_step", "automatic_run", "snapshots"],
                    "deployment": "invited_beta" if os.getenv("ORACLE_BETA_AUTH_REQUIRED") == "1" else "local",
                })
                return
            if path == "/api/v1/worlds":
                self._respond(200, {"items": self.service.list_worlds()})
                return
            pieces = path.strip("/").split("/")
            if len(pieces) >= 4 and pieces[:3] == ["api", "v1", "worlds"]:
                world_id = pieces[3]
                if len(pieces) == 4:
                    self._respond(200, self.service.get_world(world_id))
                    return
                if len(pieces) == 5 and pieces[4] == "agents":
                    query = parse_qs(parsed.query)
                    self._respond(200, self.service.list_agents(
                        world_id,
                        limit=int(query.get("limit", ["50"])[0]),
                        offset=int(query.get("offset", ["0"])[0]),
                        query=query.get("q", [""])[0],
                    ))
                    return
                if len(pieces) == 6 and pieces[4] == "agents":
                    self._respond(200, self.service.get_agent(world_id, pieces[5]))
                    return
                if len(pieces) == 5 and pieces[4] == "snapshots":
                    self._respond(200, {"items": self.service.list_snapshots(world_id)})
                    return
                if len(pieces) == 5 and pieces[4] == "audit":
                    self._respond(200, {"items": self.service.get_audit(world_id)})
                    return
            self._error(404, "NOT_FOUND", "Route not found.")
        except (NotFoundError, ConflictError, IntegrityError, ValidationError, ValueError) as exc:
            self._handle_expected(exc)
        except Exception:
            LOGGER.exception("Unhandled GET error")
            self._error(500, "INTERNAL_ERROR", "An internal error occurred.")

    def do_POST(self) -> None:
        if not self._require_auth():
            return
        path = urlsplit(self.path).path
        try:
            data = self._body()
            if path == "/api/v1/worlds":
                self._respond(201, self.service.create_world(data))
                return
            pieces = path.strip("/").split("/")
            if len(pieces) >= 5 and pieces[:3] == ["api", "v1", "worlds"]:
                world_id = pieces[3]
                action = pieces[4]
                if len(pieces) == 5:
                    if action in ("start", "resume"):
                        self._fields(data, set())
                        self._respond(200, self.service.set_status(world_id, "running"))
                        return
                    if action == "pause":
                        self._fields(data, set())
                        self._respond(200, self.service.set_status(world_id, "paused"))
                        return
                    if action == "step":
                        self._fields(data, {"ticks"})
                        self._respond(200, self.service.step(world_id, data.get("ticks", 1)))
                        return
                    if action == "speed":
                        self._fields(data, {"ticks_per_second"})
                        self._respond(200, self.service.set_speed(world_id, data.get("ticks_per_second")))
                        return
                    if action == "snapshots":
                        self._fields(data, {"name"})
                        self._respond(201, self.service.create_snapshot(world_id, data.get("name", "")))
                        return
                if len(pieces) == 7 and action == "snapshots" and pieces[6] == "restore":
                    self._fields(data, set())
                    self._respond(200, self.service.restore_snapshot(world_id, pieces[5]))
                    return
            self._error(404, "NOT_FOUND", "Route not found.")
        except (NotFoundError, ConflictError, IntegrityError, ValidationError, ValueError) as exc:
            self._handle_expected(exc)
        except Exception:
            LOGGER.exception("Unhandled POST error")
            self._error(500, "INTERNAL_ERROR", "An internal error occurred.")

    def _handle_expected(self, exc: Exception) -> None:
        if isinstance(exc, NotFoundError):
            self._error(404, "NOT_FOUND", str(exc))
        elif isinstance(exc, ConflictError):
            self._error(409, "CONFLICT", str(exc))
        elif isinstance(exc, IntegrityError):
            self._error(409, "INTEGRITY_ERROR", str(exc))
        elif isinstance(exc, ValidationError):
            self._error(422, "VALIDATION_ERROR", str(exc), {"field": exc.field})
        else:
            self._error(422, "VALIDATION_ERROR", str(exc))


def run_worker(service: WorldService, stop: threading.Event) -> None:
    while not stop.wait(0.1):
        try:
            service.automatic_ticks()
        except Exception:
            LOGGER.exception("Simulation worker tick failed")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the ORACLE API and web UI.")
    parser.add_argument("--host", default=os.getenv("ORACLE_HOST", "0.0.0.0"))
    parser.add_argument("--port", type=int, default=int(os.getenv("ORACLE_PORT", "8000")))
    parser.add_argument("--db", default=os.getenv("ORACLE_DB", ".oracle/oracle.db"))
    parser.add_argument("--example", action="store_true", help="Seed a reproducible example world if the database is empty.")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    beta_auth = os.getenv("ORACLE_BETA_AUTH_REQUIRED") == "1"
    if beta_auth:
        username = os.getenv("ORACLE_BETA_USERNAME", "")
        password = os.getenv("ORACLE_BETA_PASSWORD", "")
        if not username or ":" in username or len(password) < 24:
            parser.error("Beta access requires a username and a password of at least 24 characters.")
    service = WorldService(
        args.db,
        max_worlds=4 if beta_auth else None,
        max_snapshots_per_world=12 if beta_auth else None,
    )
    if args.example:
        service.ensure_example_world()
    OracleHandler.service = service
    stop = threading.Event()
    worker = threading.Thread(target=run_worker, args=(service, stop), name="oracle-sim-worker", daemon=True)
    worker.start()
    server = ThreadingHTTPServer((args.host, args.port), OracleHandler)
    LOGGER.info("ORACLE listening on http://%s:%s", args.host, args.port)
    try:
        server.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()
        worker.join(timeout=2)


if __name__ == "__main__":
    main()

