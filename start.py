"""Loopback only. The landing page and reference clip require no ML dependencies."""

import argparse
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
from urllib.parse import urlsplit
import webbrowser
from threading import BoundedSemaphore

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from lightman.evidence import verify
from lightman.companion import bridge
from lightman import dialogue, plan, semantic, sources
from lightman.interview_context import text_report
from lightman.stream_hub import discard_rejected_body, handle, hub

SEARCH_LIMIT = BoundedSemaphore(3)
PAGES = {
    "/": "index.html",
    "/docs/benchmark.html": "docs/benchmark.html",
    "/docs/gallery.html": "docs/gallery.html",
    "/live": "src/lightman/realtime.html",
    "/reports/entrevista-v13.html": "reports/entrevista-v13.html",
}


ASSETS = {
    "/docs/lightman-live.mp4": "video/mp4",
    "/docs/samples/kennedy.mp4": "video/mp4",
    "/docs/samples/reagan.mp4": "video/mp4",
    "/docs/samples/armstrong.m4a": "audio/mp4",
    "/docs/logo.svg": "image/svg+xml",
}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def respond(self, body, typ, status):
        media = typ in ("video/mp4", "audio/mp4")
        size = len(body)
        content_range = None
        if media and "Range" in self.headers:
            # A single range is sufficient for native HTML audio/video seeking.
            match = re.fullmatch(
                r"bytes=([0-9]{0,16})-([0-9]{0,16})", self.headers["Range"]
            )
            if match and any(match.groups()):
                a, b = match.groups()
                first = int(a) if a else max(0, size - int(b))
                last = min(size - 1, int(b)) if a and b else size - 1
                if first <= last:
                    status = 206
                    content_range = f"bytes {first}-{last}/{size}"
                    body = body[first : last + 1]
                else:
                    status = 416
                    content_range = f"bytes */{size}"
                    body = b""
        self.send_response(status)
        if media:
            self.send_header("Accept-Ranges", "bytes")
        if content_range:
            self.send_header("Content-Range", content_range)
        self.send_header(
            "Content-Type", typ if typ in ASSETS.values() else typ + "; charset=utf-8"
        )
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; connect-src 'self'; img-src data: 'self'; media-src data: blob: 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; object-src 'none'; base-uri 'none'",
        )
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            # Navigation, seeking and switching clips can cancel an in-flight response.
            self.close_connection = True

    def _send_json(self, data, status=200):
        self.respond(
            json.dumps(data, ensure_ascii=False).encode(), "application/json", status
        )

    def _send_html(self, html, status=200):
        self.respond(html.encode(), "text/html", status)

    def local(self):
        return self.headers.get("Host") in {
            f"{name}:{self.server.server_port}" for name in ("localhost", "127.0.0.1")
        }

    def do_GET(self):
        path = urlsplit(self.path).path
        if not self.local():
            return self._send_html("Local access only", 403)
        if path.startswith("/mcp/"):
            return self._send_json({}, 405)
        if path in ASSETS:
            return self.respond((ROOT / path[1:]).read_bytes(), ASSETS[path], 200)
        if path not in PAGES:
            return self._send_html("Not found", 404)
        self.respond((ROOT / PAGES[path]).read_bytes(), "text/html", 200)

    def do_POST(self):
        if self.path == "/api/realtime":
            return handle(self)
        mcp = re.fullmatch(r"/mcp/([a-f0-9]{48})", self.path)
        if not mcp and self.path not in (
            "/api/studio/companion",
            "/api/studio/compare",
            "/api/studio/research",
            "/api/studio/plan",
        ):
            return self._send_json({}, 404)
        if (
            not self.local()
            or (
                not (mcp and "Origin" not in self.headers)
                and self.headers.get("Origin") != "http://" + self.headers["Host"]
            )
            or self.headers.get_content_type() != "application/json"
        ):
            discard_rejected_body(self, 131072)
            return self._send_json({}, 403)
        try:
            size = int(self.headers["Content-Length"] or 0)
            if not 0 < size <= 131072:
                raise ValueError
            body = json.loads(self.rfile.read(size))
            if not isinstance(body, dict):
                raise ValueError
            if mcp:
                reply, status = bridge.exchange(mcp.group(1), body)
                if status == 202:
                    return self.respond(b"", "application/json", 202)
                return self._send_json(reply, status)
            if self.path == "/api/studio/companion":
                return self._send_json(*bridge.control(body, self.server.server_port))
            if self.path == "/api/studio/plan":
                return self._send_json(*plan.handle(body))
            if self.path == "/api/studio/research":
                if (
                    set(body) - {"query", "language", "claim"}
                    or not isinstance(body.get("claim", ""), str)
                    or len(body.get("claim", "")) > 500
                ):
                    raise ValueError
                if not SEARCH_LIMIT.acquire(blocking=False):
                    return self._send_json(
                        {"error": "Other searches in progress. Try again shortly."}, 429
                    )
                try:
                    found = sources.lookup(
                        body.get("query"),
                        body.get("language", "en"),
                        claim=body.get("claim", ""),
                    )
                    try:
                        found["results"] = semantic.annotate(
                            found["results"], body.get("claim", "")
                        )
                    except (ImportError, OSError, ValueError, RuntimeError):
                        found["model_unavailable"] = True
                    return self._send_json(found)
                finally:
                    SEARCH_LIMIT.release()
            if not isinstance(body.get("text"), str):
                raise ValueError
            lines = body["text"].splitlines()
            if len(lines) > 160:
                raise ValueError
            report = text_report(body["text"])
            ctx = report["interview_context"]
            meaning = []
            missing = False
            if body.get("semantic") is True:
                try:
                    semantic.load_model()
                    compare = (
                        dialogue.compare
                        if body.get("dialogue") is True
                        else semantic.compare_meaning
                    )
                    meaning = compare(
                        report["transcripts"], expanded=body.get("expanded") is True
                    )
                except (ImportError, OSError, ValueError, RuntimeError):
                    missing = True
            facts = verify(
                report["transcripts"], body.get("references", []), passages=True
            )
        except (ValueError, TypeError, RecursionError):
            return self._send_json(
                {"error": "Check the text, timestamps and reference format."}, 400
            )
        self._send_json(
            dict(
                pairs=ctx["contradictions"],
                unknown=ctx["unknown_turns"],
                facts=facts,
                semantic=meaning,
                model_unavailable=missing,
            )
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        url = f"http://127.0.0.1:{server.server_port}/" + ("live" if args.live else "")
        print("Lie To Me", url, flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            hub.close()


if __name__ == "__main__":
    main()
