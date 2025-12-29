import json
import os
import tempfile
import threading
import unittest
from http import HTTPStatus
from http.client import HTTPConnection

from app import db, server


class TestServerAPI(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "dinodone.db")
        db.init_database(self.db_path, server.rng_for_request())
        self.env_backup = os.environ.get("DINODONE_DB_PATH")
        os.environ["DINODONE_DB_PATH"] = self.db_path
        self.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.DinoDoneHandler)
        self.host, self.port = self.httpd.server_address
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.httpd.shutdown()
        self.thread.join(timeout=2)
        self.httpd.server_close()
        if self.env_backup is None:
            os.environ.pop("DINODONE_DB_PATH", None)
        else:
            os.environ["DINODONE_DB_PATH"] = self.env_backup
        self.tmpdir.cleanup()

    def request_json(self, method, path, payload=None):
        conn = HTTPConnection(self.host, self.port, timeout=3)
        body = None
        headers = {}
        if payload is not None:
            body = json.dumps(payload)
            headers["Content-Type"] = "application/json"
        conn.request(method, path, body=body, headers=headers)
        resp = conn.getresponse()
        data = resp.read()
        conn.close()
        return resp.status, json.loads(data.decode("utf-8")) if data else {}

    def test_get_endpoints(self):
        cases = [
            ("/api/health", "status"),
            ("/api/board", "pool"),
            ("/api/settings", "display_from"),
            ("/api/chores", "chores"),
        ]
        for path, key in cases:
            with self.subTest(path=path):
                status, payload = self.request_json("GET", path)
                self.assertEqual(status, HTTPStatus.OK)
                self.assertIn(key, payload)

    def test_move_copy(self):
        _, board = self.request_json("GET", "/api/board")
        copy_id = board["pool"][0]["id"]
        actor_id = board["actors"][0]["id"]
        status, payload = self.request_json(
            "POST",
            "/api/move",
            {"copy_id": copy_id, "actor_id": actor_id},
        )
        self.assertEqual(status, HTTPStatus.OK)
        self.assertTrue(payload.get("ok"))
        _, board_after = self.request_json("GET", "/api/board")
        moved = [c for c in board_after["by_actor"][str(actor_id)] if c["id"] == copy_id]
        self.assertTrue(moved)

    def test_clear_board(self):
        status, payload = self.request_json("POST", "/api/clear_board", {})
        self.assertEqual(status, HTTPStatus.OK)
        self.assertIn("display_from", payload)
        _, board_after = self.request_json("GET", "/api/board")
        self.assertEqual(len(board_after["pool"]), 0)

    def test_refresh_pool(self):
        status, payload = self.request_json("POST", "/api/refresh_pool", {})
        self.assertEqual(status, HTTPStatus.OK)
        self.assertTrue(payload.get("ok"))

    def test_display_from(self):
        status, payload = self.request_json(
            "POST",
            "/api/display_from",
            {"display_from": "1970-01-01T00:00:00Z"},
        )
        self.assertEqual(status, HTTPStatus.OK)
        self.assertEqual(payload.get("display_from"), "1970-01-01T00:00:00Z")

    def test_404(self):
        conn = HTTPConnection(self.host, self.port, timeout=3)
        conn.request("GET", "/api/nope")
        resp = conn.getresponse()
        resp.read()
        conn.close()
        self.assertEqual(resp.status, HTTPStatus.NOT_FOUND)


if __name__ == "__main__":
    unittest.main()
