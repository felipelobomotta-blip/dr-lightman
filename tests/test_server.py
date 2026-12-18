from pathlib import Path
import http.client
import json
import sys
import threading
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from start import Handler, ThreadingHTTPServer, hub


class Loopback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(2)

    def send(self, path, body=None, origin=None):
        c = http.client.HTTPConnection(*self.server.server_address, timeout=5)
        try:
            headers = {
                "Origin": origin or f"http://127.0.0.1:{self.server.server_port}",
                "Content-Type": "application/json",
                "X-Lightman": "live",
            }
            c.request(
                "GET" if body is None else "POST",
                path,
                json.dumps(body) if body is not None else None,
                headers,
            )
            r = c.getresponse()
            return r.status, r.headers, r.read()
        finally:
            c.close()

    def test_no_disk_or_device_access_on_load(self):
        for path in ("/", "/live", "/reports/entrevista-v13.html"):
            code, headers, content = self.send(path)
            self.assertEqual(code, 200)
            self.assertIn(b"Lightman", content)
            self.assertEqual(headers["Cache-Control"], "no-store")
            self.assertEqual(headers["X-Frame-Options"], "DENY")
        self.assertIsNone(hub.proc)
        for path in (
            "/models/speaker.onnx",
            "/../start.py",
            "/uploads/x",
            "/reports/v15-small.json",
            "/.git/config",
        ):
            self.assertEqual(self.send(path)[0], 404)

    def test_public_film_only(self):
        status, headers, body = self.send("/docs/lightman-live.mp4")
        self.assertEqual(status, 200)
        self.assertEqual(headers["Content-Type"], "video/mp4")
        self.assertEqual(body[4:8], b"ftyp")
        self.assertEqual(self.send("/docs/other.mp4")[0], 404)
        self.assertIsNone(hub.proc)

    def test_cross_site_start_blocked(self):
        self.assertEqual(
            self.send("/api/realtime", {"op": "start"}, "https://example.org")[0], 403
        )
        self.assertIsNone(hub.proc)

    def test_cross_site_errors_reach_the_client(self):
        for _ in range(12):
            for endpoint in ("/api/realtime", "/api/studio/compare"):
                status, _, body = self.send(
                    endpoint, {"op": "state"}, "https://example.org"
                )
                self.assertEqual(status, 403)
                self.assertIsInstance(json.loads(body), dict)
        self.assertIsNone(hub.proc)

    def test_comparisons(self):
        for who, place, expected in [
            (1, "no galpão", 1),
            (2, "no galpão", 0),
            (1, "na loja", 0),
        ]:
            raw = f"0 | 2 | R:1 | Cheguei no galpão às 08:30.\n3 | 5 | R:{who} | Cheguei {place} às 09:30."
            status, _, content = self.send("/api/studio/compare", dict(text=raw))
            self.assertEqual(status, 200)
            self.assertEqual(len(json.loads(content)["pairs"]), expected)
        self.assertEqual(self.send("/api/studio/compare", {"text": "invalid"})[0], 400)
