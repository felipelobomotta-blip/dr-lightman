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

    def send(self, path, body=None, origin=None, byte_range=None):
        c = http.client.HTTPConnection(*self.server.server_address, timeout=5)
        try:
            headers = {
                "Origin": origin or f"http://127.0.0.1:{self.server.server_port}",
                "Content-Type": "application/json",
                "X-Lightman": "live",
            }
            if byte_range:
                headers["Range"] = byte_range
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
            self.assertIn(b"Lie To Me", content)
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

    def test_seekable_clips(self):
        for name in ("kennedy.mp4", "reagan.mp4", "armstrong.m4a"):
            url = "/docs/samples/" + name
            raw = (Path(__file__).resolve().parents[1] / url[1:]).read_bytes()
            for spec, expected in (
                ("3-9", raw[3:10]),
                ("-7", raw[-7:]),
                (f"{len(raw) - 7}-", raw[-7:]),
            ):
                code, headers, body = self.send(url, byte_range="bytes=" + spec)
                self.assertEqual(code, 206)
                self.assertEqual(headers["Accept-Ranges"], "bytes")
                self.assertEqual(body, expected)
                self.assertEqual(int(headers["Content-Length"]), len(expected))

    def test_past_end(self):
        code, headers, body = self.send(
            "/docs/samples/kennedy.mp4", byte_range="bytes=999999999-"
        )
        self.assertEqual(code, 416)
        self.assertTrue(headers["Content-Range"].startswith("bytes */"))
        self.assertEqual(body, b"")

    def test_gallery_allowlist(self):
        for name in ("/docs/gallery.html", "/docs/benchmark.html", "/docs/logo.svg"):
            self.assertEqual(self.send(name)[0], 200)
        for name in (
            "/docs/samples/../logo.svg",
            "/docs/samples/other.mp4",
            "/docs/samples/segmented.json",
        ):
            self.assertEqual(self.send(name)[0], 404)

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

    def test_plan_is_manual_and_same_origin(self):
        from unittest.mock import patch

        path = "/api/studio/plan"
        with patch("start.plan.executable", return_value=None) as binary:
            self.assertEqual(
                self.send(path, {"op": "status"}, "https://example.org")[0], 403
            )
            self.assertEqual(
                self.send(path, {"op": "review", "packet": "text"})[0], 400
            )
            binary.assert_not_called()
            self.assertEqual(self.send(path, {"op": "status"})[0], 503)
            binary.assert_called_once()

    def test_mcp_origin_and_revocation(self):
        from lightman.companion import bridge

        path = "/api/studio/companion"
        request = {"op": "open", "confirm": True}
        self.assertEqual(self.send(path, request, "https://example.org")[0], 403)
        self.assertEqual(self.send(path, {"op": "open"})[0], 403)
        _, _, data = self.send(path, request)
        session = json.loads(data)
        route = "/mcp/" + session["token"]
        rpc = dict(jsonrpc="2.0", method="tools/list", id=1)
        try:
            self.assertEqual(self.send(route)[0], 405)
            self.assertEqual(self.send(route, rpc, "https://example.org")[0], 403)
            self.assertEqual(self.send(route, rpc)[0], 200)
            self.assertEqual(
                self.send(
                    route, dict(jsonrpc="2.0", method="notifications/initialized")
                )[::2],
                (202, b""),
            )
        finally:
            bridge.control({"op": "close", "owner": session["owner"]})
        self.assertEqual(self.send(route, rpc)[0], 404)

    def test_local_records(self):
        path = "/api/studio/compare"
        payload = dict(
            text="0|1|R:7|Pedido 5 custou 10 reais.",
            references=[
                dict(
                    statement="Pedido 5 custou 9 reais.",
                    source="https://example.org/log",
                    as_of="2026-12-20",
                )
            ],
        )
        status, _, body = self.send(path, payload)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["facts"][0]["status"], "conflict")
        self.assertEqual(self.send(path, payload, "https://example.org")[0], 403)
        self.assertEqual(self.send(path, dict(payload, references=[None]))[0], 400)
        _, _, again = self.send(path, dict(text=payload["text"]))
        self.assertEqual(json.loads(again)["facts"][0]["status"], "unknown")

    def test_research_is_explicit_and_separates_claim(self):
        from unittest.mock import patch

        path = "/api/studio/research"
        data = dict(
            query="Public topic", language="en", claim="Private interview words"
        )
        with patch("start.sources.lookup", return_value={"results": []}) as lookup:
            self.assertEqual(self.send(path, data, "https://example.org")[0], 403)
            self.assertEqual(
                self.send(path, dict(data, url="https://example.org"))[0], 400
            )
            self.assertEqual(
                self.send(
                    "/api/studio/compare", dict(text="0|1|R:a|We arrived at noon.")
                )[0],
                200,
            )
            lookup.assert_not_called()
            self.assertEqual(self.send(path, data)[0], 200)
            lookup.assert_called_once_with("Public topic", "en", claim=data["claim"])

    def test_model_absence_keeps_literal_comparisons(self):
        from unittest.mock import patch

        with patch("start.semantic.load_model", side_effect=FileNotFoundError()):
            status, _, body = self.send(
                "/api/studio/compare",
                dict(semantic=True, text="0|1|R:1|Bus 2 arrived at 09:00."),
            )
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertTrue(data["model_unavailable"])
            self.assertFalse(data["semantic"])
            self.assertEqual(data["facts"][0]["status"], "unknown")
