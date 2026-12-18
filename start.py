"""Loopback only. The landing page and reference clip require no ML dependencies."""

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
from urllib.parse import urlsplit
import webbrowser

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from lightman.interview_context import text_report
from lightman.stream_hub import discard_rejected_body, handle, hub

PAGES = {
    "/": "index.html",
    "/live": "src/lightman/realtime.html",
    "/reports/entrevista-v13.html": "reports/entrevista-v13.html",
}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def respond(self, body, typ, status):
        self.send_response(status)
        self.send_header(
            "Content-Type", typ if typ == "video/mp4" else typ + "; charset=utf-8"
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
        self.wfile.write(body)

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
        if path == "/docs/lightman-live.mp4":
            return self.respond(
                (ROOT / "docs/lightman-live.mp4").read_bytes(), "video/mp4", 200
            )
        if path not in PAGES:
            return self._send_html("Not found", 404)
        self.respond((ROOT / PAGES[path]).read_bytes(), "text/html", 200)

    def do_POST(self):
        if self.path == "/api/realtime":
            return handle(self)
        if self.path != "/api/studio/compare":
            return self._send_json({}, 404)
        if (
            not self.local()
            or self.headers.get("Origin") != "http://" + self.headers["Host"]
            or self.headers.get_content_type() != "application/json"
        ):
            discard_rejected_body(self, 131072)
            return self._send_json({}, 403)
        try:
            size = int(self.headers["Content-Length"] or 0)
            if not 0 < size <= 131072:
                raise ValueError
            body = json.loads(self.rfile.read(size))
            if not isinstance(body, dict) or not isinstance(body.get("text"), str):
                raise ValueError
            lines = body["text"].splitlines()
            if len(lines) > 160:
                raise ValueError
            ctx = text_report(body["text"])["interview_context"]
        except (ValueError, TypeError, RecursionError):
            return self._send_json({"error": "Confira o texto e os horários."}, 400)
        self._send_json(dict(pairs=ctx["contradictions"], unknown=ctx["unknown_turns"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        url = f"http://127.0.0.1:{server.server_port}/" + ("live" if args.live else "")
        print("Lightman Studio", url, flush=True)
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
