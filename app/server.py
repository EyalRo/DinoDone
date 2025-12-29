"""Dino Done HTTP server for DSM."""

from __future__ import annotations

import json
import os
import posixpath
import random
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ThreadingMixIn
from typing import TypedDict, cast
from urllib.parse import urlparse

from app import db

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
DEFAULT_DB_PATH = "/var/packages/dinodone/var/data/dinodone.db"
DEFAULT_ASSETS_DIR = "/var/packages/dinodone/var/assets"


class ThreadingHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True


def get_env_seed() -> int | None:
    seed = os.getenv("DINODONE_SEED")
    if seed is None or seed == "":
        return None
    try:
        return int(seed)
    except ValueError:
        return None


def rng_for_request() -> random.Random:
    seed = get_env_seed()
    return random.Random(seed) if seed is not None else random.Random()


class MovePayload(TypedDict):
    copy_id: int
    actor_id: int | None


class DisplayFromPayload(TypedDict):
    display_from: str | None


class DinoDoneHandler(BaseHTTPRequestHandler):
    server_version = "DinoDone/0.1"

    def log_message(self, fmt: str, *args) -> None:
        # Log to stdout for DSM log capture.
        super().log_message(fmt, *args)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path.startswith("/api/"):
            self.handle_api_get(parsed.path)
            return
        self.serve_static(parsed.path)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path.startswith("/api/"):
            self.handle_api_post(parsed.path)
            return
        self.send_error(HTTPStatus.NOT_FOUND, "Not Found")

    def handle_api_get(self, path: str) -> None:
        match path:
            case "/api/board":
                data = self.with_db(db.get_board)
                self.send_json(data)
            case "/api/settings":
                settings = self.with_db(lambda conn: {"display_from": db.get_display_from(conn)})
                self.send_json(settings)
            case "/api/chores":
                chores = self.with_db(db.get_chores)
                self.send_json({"chores": chores})
            case "/api/health":
                self.send_json({"status": "ok"})
            case _:
                self.send_error(HTTPStatus.NOT_FOUND, "Not Found")

    def handle_api_post(self, path: str) -> None:
        match path:
            case "/api/move":
                payload = cast(MovePayload, self.read_json())
                copy_id = int(payload.get("copy_id"))
                actor_id = payload.get("actor_id")
                actor_id = int(actor_id) if actor_id not in (None, "", "null") else None
                self.with_db(lambda conn: db.move_copy(conn, copy_id, actor_id))
                self.send_json({"ok": True})
            case "/api/refresh_pool":
                self.with_db(lambda conn: db.refresh_pool(conn, rng_for_request()))
                self.send_json({"ok": True})
            case "/api/clear_board":
                display_from = self.with_db(db.clear_board)
                self.send_json({"display_from": display_from})
            case "/api/display_from":
                payload = cast(DisplayFromPayload, self.read_json())
                display_from = payload.get("display_from")
                display_from = self.with_db(lambda conn: db.set_display_from(conn, display_from))
                self.send_json({"display_from": display_from})
            case _:
                self.send_error(HTTPStatus.NOT_FOUND, "Not Found")

    def read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length) if length > 0 else b"{}"
        try:
            return json.loads(body.decode("utf-8"))
        except json.JSONDecodeError:
            return {}

    def send_json(self, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def serve_static(self, path: str) -> None:
        if path == "/":
            path = "/index.html"
        path = posixpath.normpath(path)
        if path.startswith("../"):
            self.send_error(HTTPStatus.FORBIDDEN, "Forbidden")
            return

        if path.startswith("/assets/"):
            asset_path = self.find_asset(path)
            if asset_path:
                self.send_file(asset_path)
                return
            self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
            return

        file_path = os.path.join(STATIC_DIR, path.lstrip("/"))
        if not os.path.isfile(file_path):
            self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
            return
        self.send_file(file_path)

    def find_asset(self, path: str) -> str | None:
        assets_dir = os.getenv("DINODONE_ASSETS_DIR", DEFAULT_ASSETS_DIR)
        rel = path.lstrip("/")
        candidate = os.path.join(assets_dir, rel)
        if os.path.isfile(candidate):
            return candidate
        fallback = os.path.join(STATIC_DIR, rel)
        if os.path.isfile(fallback):
            return fallback
        return None

    def send_file(self, file_path: str) -> None:
        ext = os.path.splitext(file_path)[1].lower()
        content_type = {
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "application/javascript",
            ".png": "image/png",
            ".svg": "image/svg+xml",
        }.get(ext, "application/octet-stream")
        with open(file_path, "rb") as f:
            data = f.read()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def with_db(self, fn):
        db_path = os.getenv("DINODONE_DB_PATH", DEFAULT_DB_PATH)
        conn = db.connect(db_path)
        try:
            return fn(conn)
        finally:
            conn.close()


def main() -> None:
    host = os.getenv("DINODONE_BIND_HOST", "0.0.0.0")
    port = int(os.getenv("DINODONE_PORT", "8090"))
    db_path = os.getenv("DINODONE_DB_PATH", DEFAULT_DB_PATH)
    rng = rng_for_request()
    db.init_database(db_path, rng)

    server = ThreadingHTTPServer((host, port), DinoDoneHandler)
    print(f"Dino Done listening on {host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
