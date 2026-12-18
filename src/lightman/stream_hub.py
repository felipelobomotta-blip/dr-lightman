"""Canal de captura restrito a uma aba local. Não grava dados da sessão."""

import atexit
import json
import multiprocessing as mp
import os
import secrets
import threading
import time

IDLE_SECONDS = 12


def worker(conn, options):
    os.environ.update(
        HF_HUB_OFFLINE="1",
        HF_HUB_DISABLE_TELEMETRY="1",
        PYANNOTE_METRICS_ENABLED="0",
        OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="2",
        OMP_NUM_THREADS="2",
        OPENCV_LOG_LEVEL="ERROR",
    )
    session = None
    try:
        from .stream_session import Session

        session = Session(options)
        session.start()
        while conn.poll(IDLE_SECONDS):
            op, roles = conn.recv()
            if op == "state":
                conn.send(session.snapshot())
            elif op == "calibrate":
                session.recalibrate()
                conn.send(dict(ok=True))
            elif op == "stop":
                session.stop()
                conn.send(dict(released=True))
                break
            elif op == "review":
                session.stop(review=True)
                from .stream_review import review

                try:
                    conn.send(dict(page=review(session, roles)))
                except ValueError as exc:
                    conn.send(dict(error=str(exc)))
                except Exception as exc:
                    conn.send(dict(error="Review failed · " + type(exc).__name__))
                break
    except (EOFError, BrokenPipeError):
        pass
    finally:
        if session is not None:
            session.halt.set()
            session.exit.set()
        conn.close()


def devices():
    import sounddevice as sd

    devices = []
    for i, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] <= 0:
            continue
        try:
            sd.check_input_settings(
                device=i, channels=1, samplerate=16000, dtype="float32"
            )
        except sd.PortAudioError:
            continue
        devices.append(
            dict(id=i, name=d["name"], api=sd.query_hostapis(d["hostapi"])["name"])
        )
    return devices


def validate(payload):
    camera = payload.get("camera", 0)
    mic = payload.get("mic")
    language = payload.get("language", "en")
    demo = payload.get("demo", False)
    model = payload.get("model", "small")
    if (
        type(camera) != int
        or not 0 <= camera <= 9
        or mic is not None
        and (type(mic) != int or not 0 <= mic < 2048)
        or type(demo) != bool
        or language not in ("en", "pt")
        or model not in ("tiny", "base", "small")
    ):
        raise ValueError("Invalid device, language or model selection.")
    return dict(camera=camera, mic=mic, demo=demo, model=model, language="pt" if demo else language)


class Hub:
    def __init__(self):
        self.lock = threading.RLock()
        self.proc = None
        self.conn = None
        self.key = None
        self.last = 0

    def close(self):
        with self.lock:
            if self.conn is not None:
                self.conn.close()
            if self.proc is not None:
                self.proc.join(0.6)
                if self.proc.is_alive():
                    self.proc.terminate()
                    self.proc.join(2)
                self.proc.close()
            self.proc = self.key = self.conn = None

    def watch(self, key):
        while True:
            time.sleep(1)
            with self.lock:
                if key != self.key:
                    return
                if (
                    not self.proc.is_alive()
                    or time.monotonic() - self.last > IDLE_SECONDS
                ):
                    self.close()
                    return

    def call(self, op, data):
        if op == "devices":
            try:
                return 200, dict(mics=devices())
            except Exception:
                return 200, dict(mics=[])
        with self.lock:
            if op == "start":
                if self.proc and self.proc.is_alive():
                    return 409, dict(
                        error="Close the session in the original tab first."
                    )
                self.close()
                options = validate(data)
                ctx = mp.get_context("spawn")
                self.conn, other = ctx.Pipe()
                self.proc = ctx.Process(
                    target=worker, args=(other, options), daemon=True
                )
                self.proc.start()
                other.close()
                self.key = secrets.token_hex(24)
                self.last = time.monotonic()
                threading.Thread(
                    target=self.watch, args=(self.key,), daemon=True
                ).start()
                return 201, dict(key=self.key)
            if op not in ("state", "calibrate", "stop", "review"):
                return 404, dict(error="Unknown operation.")
            if not self.key or data.get("key") != self.key:
                return 403, dict(error="Session closed or owned by another tab.")
            try:
                self.last = time.monotonic()
                roles = data.get("roles", {}) if op == "review" else {}
                if (
                    not isinstance(roles, dict)
                    or len(roles) > 24
                    or any(v not in ("P", "R:1", "R:2") for v in roles.values())
                ):
                    raise ValueError("Invalid roles.")
                self.conn.send((op, roles))
                if not self.conn.poll(90 if op == "review" else 7):
                    raise TimeoutError
                reply = self.conn.recv()
                self.last = time.monotonic()
                return 200, reply
            except (TimeoutError, EOFError, OSError):
                self.close()
                return 503, dict(
                    error="Capture stopped. Check your devices and try again."
                )
            finally:
                if op in ("stop", "review"):
                    self.close()


hub = Hub()
atexit.register(hub.close)


def discard_rejected_body(handler, limit):
    # On Windows an unread POST can reset the socket before the client gets 403.
    # Consume only a small, explicitly sized payload, without parsing or acting on it.
    try:
        size = int(handler.headers.get("Content-Length", 0))
        if 0 < size <= limit and not handler.headers.get("Transfer-Encoding"):
            handler.connection.settimeout(1)
            handler.rfile.read(size)
    except (ValueError, OSError):
        pass


def handle(handler):
    headers = handler.headers
    host = headers.get("Host", "")
    port = handler.server.server_port
    allowed = {f"localhost:{port}", f"127.0.0.1:{port}"}
    if port == 80:
        allowed.update(("localhost", "127.0.0.1"))
    if (
        host not in allowed
        or handler.client_address[0] != "127.0.0.1"
        or headers.get("Origin") != "http://" + host
        or headers.get("Sec-Fetch-Site", "same-origin") != "same-origin"
        or headers.get_content_type() != "application/json"
        or headers.get("X-Lightman") != "live"
    ):
        discard_rejected_body(handler, 2048)
        handler._send_json(dict(error="Open the local Dr. Lightman dashboard."), 403)
        return
    try:
        size = int(headers.get("Content-Length", 0))
        if not 0 < size <= 2048:
            raise ValueError
        data = json.loads(handler.rfile.read(size))
        if not isinstance(data, dict):
            raise ValueError
        status, output = hub.call(data.get("op"), data)
    except (TypeError, ValueError, RecursionError):
        handler._send_json(dict(error="Invalid capture request."), 400)
        return
    if "page" in output:
        handler._send_html(output["page"])
    else:
        handler._send_json(output, status)
