"""Motor local. A câmera e o áudio pertencem a um processo descartável por sessão."""

from __future__ import annotations
import base64
import io
from collections import deque
from pathlib import Path
from statistics import median
from queue import Queue, Empty, Full
import threading
import time
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / "models"
WINDOW = 45000
BLOCK = 1600
clock = time.monotonic


def audio_window(blocks, a, b):
    out = np.zeros(max(0, b - a) * 16, np.float32)
    for ms, x in blocks:
        k = (ms - a) * 16
        left, right = max(0, k), min(len(out), k + len(x))
        if left < right:
            out[left:right] = x[left - k : right - k]
    return out


def push_latest(q, item):
    try:
        q.put_nowait(item)
        return True
    except Full:
        try:
            q.get_nowait()
        except Empty:
            pass
        q.put_nowait(item)
        return False


def public_clip():
    import av, re, hashlib

    page = (ROOT / "reports/entrevista-v13.html").read_bytes()
    encoded = re.search(rb"data:video/mp4;base64,([A-Za-z0-9+/=]+)", page)
    raw = base64.b64decode(encoded[1])
    if (
        hashlib.sha256(raw).hexdigest()
        != "fecbbd8e722b6434818abfa205b3b2a851d229df11e370d6afe87a58475bddf8"
    ):
        raise ValueError("Unrecognized clip")
    from faster_whisper.audio import decode_audio

    return av.open(io.BytesIO(raw)), decode_audio(io.BytesIO(raw))


class BriefMotion:
    """Subida e retorno observados em vídeo. Limiares exploratórios, sem rótulo emocional."""

    channels = {
        "blink": ("Eyelids", 0.38),
        "brow": ("Eyebrows", 0.21),
        "smile": ("Mouth corners", 0.23),
    }

    def __init__(self):
        self.history = deque()
        self.active = {}

    def observe(self, ms, view):
        if (
            not view.get("face")
            or view.get("changed")
            or self.history
            and not 0 < ms - self.history[-1][0] <= 100
        ):
            self.history.clear()
            self.active.clear()
        if not view.get("face"):
            return []
        while self.history and ms - self.history[0][0] > 1100:
            self.history.popleft()
        hits = []
        if len(self.history) >= 8 and ms - self.history[0][0] >= 500:
            for key, (label, threshold) in self.channels.items():
                value = view[key]
                if key not in self.active:
                    ref = median(row[key] for _, row in self.history)
                    if value - ref < threshold:
                        continue
                    self.active[key] = (ms, ref, ms, value, 0)
                onset, ref, peak, high, count = self.active[key]
                if value - ref > 0.4 * threshold:
                    if value > high:
                        high, peak = value, ms
                    self.active[key] = (onset, ref, peak, high, count + 1)
                    continue
                del self.active[key]
                duration = ms - onset
                if count >= 2 and 60 <= duration <= 500:
                    hits.append(
                        dict(
                            kind="motion",
                            at=peak,
                            onset=onset,
                            end=ms,
                            label=label,
                            value=f"{duration} ms",
                            detail=(
                                f"Coefficient from {ref:.2f} to {high:.2f} and back in {duration} ms. "
                                f"{count} frames above the return threshold. Check the video."
                            ),
                        )
                    )
        self.history.append((ms, {k: view[k] for k in self.channels}))
        return hits


class Segmenter:
    def __init__(self, limit=60):
        self.limit = limit
        self.parts = []
        self.tail = 0
        self.lead = deque(maxlen=2)
        self.last = None

    def add(self, t, x):
        if self.last is not None and abs(t - self.last - 100) > 60:
            self.parts.clear()
            self.lead.clear()
            self.tail = 0
        self.last = t
        loud = float(np.mean(x * x)) > 1e-4
        if not self.parts:
            if not loud:
                self.lead.append((t, x))
                return
            self.parts = list(self.lead)
            self.lead.clear()
        self.parts.append((t, x))
        self.tail = 0 if loud else self.tail + 1
        if (
            self.tail >= 5
            or len(self.parts) >= self.limit
            or (self.limit > 60 and len(self.parts) >= 60 and self.tail >= 2)
        ):
            return self.finish()

    def finish(self):
        parts = self.parts
        self.parts = []
        self.tail = 0
        if len(parts) >= 7 and sum(np.mean(x * x) > 1e-4 for _, x in parts) >= 2:
            return parts[0][0], np.concatenate([x for _, x in parts])


def usable_segment(segment, duration):
    """Reject empty, improbable or runaway decodes. Keep ordinary repetitions."""
    tokens = segment.text.casefold().split()
    span = min(duration, segment.end) - segment.start
    if (
        not tokens
        or span <= 0
        or segment.no_speech_prob > 0.8
        or segment.avg_logprob < -1.4
    ):
        return False
    if len(tokens) > max(9, 8 * span + 3) or len(segment.text) > max(
        80, 55 * span + 20
    ):
        return False
    if len(tokens) >= 10 and len(set(tokens)) / len(tokens) < 0.26:
        return False
    return True


class Reference:
    """Per-session visual reference. Do not compare across tracking interruptions."""

    def __init__(self):
        self.rows = deque(maxlen=140)
        self.last = None
        self.values = None
        self.streak = [0, 0]

    def sample(self, ms, view):
        mark = view.get("face")
        if view.get("changed") or self.last is not None and ms - self.last > 600:
            self.__init__()
        if not mark:
            self.streak = [0, 0]
            return []
        if self.last is not None and ms - self.last > 150:
            self.streak = [0, 0]
        self.last = ms
        if self.values is None:
            if not self.rows or ms - self.rows[-1][0] >= 80:
                self.rows.append((ms, mark[0], mark[1]))
            if len(self.rows) >= 40:
                stats = []
                for col in (1, 2):
                    values = [r[col] for r in self.rows]
                    center = median(values)
                    stats.append((center, median(abs(v - center) for v in values)))
                self.values = stats
            return []
        events = []
        for i, (label, floor, unit) in enumerate(
            (("Eye-line tilt", 8, "°"), ("Lip gap", 12, "%"))
        ):
            center, mad = self.values[i]
            offset = mark[i] - center
            active = (abs(offset) if i == 0 else offset) >= max(floor, 4 * mad)
            self.streak[i] = self.streak[i] + 1 if active else 0
            if self.streak[i] == 3:
                events.append((label, f"{mark[i]:.1f}{unit} · ref. {center:.1f}{unit}"))
        return events


class Session:
    def __init__(self, options):
        self.opts = options
        self.demo = options.get("demo", False)
        self.exit = threading.Event()
        self.halt = threading.Event()
        self.audio_done = threading.Event()
        self.speech_done = threading.Event()
        self.lock = threading.RLock()
        self.start_time = None
        self.sync = deque(maxlen=40)
        self.frames = deque(maxlen=1500)
        self.blocks = deque(maxlen=WINDOW // 100)
        self.motion = BriefMotion()
        self.reference = Reference()
        self.trend = deque(maxlen=120)
        self.turns = deque(maxlen=150)
        self.events = deque(maxlen=80)
        self.pitches = deque(maxlen=750)
        self.last_event = {}
        self.audio_q = Queue(24)
        self.speech_q = Queue(4)
        self.sync_q = Queue(1)
        self.segmenter = Segmenter(90)
        self.status = dict(
            phase="Loading local models",
            face=None,
            mic=False,
            asr="Starting",
            talk=None,
            talk_ms=None,
            pose=None,
            frames=0,
            blocks=0,
            missed=0,
            delayed=0,
            filtered=0,
            rate=0,
            error="",
            demo=self.demo,
            voiceModel=options.get("model", "small"),
        )
        self.origin = clock()
        self.threads = []
        self.reset_at = 0
        self.face_since = -1
        self.fps = deque(maxlen=30)

    def recalibrate(self):
        with self.lock:
            self.reference = Reference()
            self.motion = BriefMotion()
            self.pitches.clear()
            self.trend.clear()
            self.reset_at = self.now()
            self.status.update(
                median=None, calibrated=0, visual_samples=0, visual_ref=None
            )

    def now(self):
        return int((clock() - self.start_time) * 1000) if self.start_time else 0

    def fail(self, msg):
        if not self.halt.is_set():
            self.status.update(phase="Session interrupted", error=msg)
        self.halt.set()

    def spawn(self, fn):
        thread = threading.Thread(target=fn, daemon=True, name=fn.__name__)
        self.threads.append(thread)
        thread.start()
        return thread

    def event(self, ms, kind, value, threshold=1800):
        with self.lock:
            if ms - self.last_event.get(kind, -10000) >= threshold:
                self.last_event[kind] = ms
                self.events.append(dict(at=ms, label=kind, value=value))

    def enqueue(self, part):
        if part and not push_latest(self.speech_q, part):
            self.status["delayed"] += 1

    def audio_loop(self):
        from .scope import acoustic

        quiet = None
        prev = None
        try:
            while not self.halt.is_set() or not self.audio_q.empty():
                try:
                    t, x = self.audio_q.get(timeout=0.12)
                except Empty:
                    continue
                if prev is not None and t - prev > 160:
                    quiet = None
                prev = t
                self.enqueue(self.segmenter.add(t, x))
                samples, _ = acoustic(x)
                valid = [f for f, db in samples[:2] if f and db > -40]
                hz = round(float(np.median(valid)), 1) if valid else None
                db = round(float(10 * np.log10(1e-10 + np.mean(x * x))), 1)
                if db < -40:
                    if quiet is None:
                        quiet = t
                elif quiet is not None:
                    if quiet > 0 and t - quiet >= 300:
                        self.event(quiet, "Low audio", f"{t - quiet} ms", 300)
                    quiet = None
                with self.lock:
                    if hz and t >= self.reset_at and len(self.pitches) < 50:
                        self.pitches.append(hz)
                    ref = (
                        round(float(np.median(self.pitches)), 1)
                        if len(self.pitches) >= 50
                        else None
                    )
                    self.blocks.append((t, x))
                    while self.blocks and self.blocks[0][0] < t + 100 - WINDOW:
                        self.blocks.popleft()
                    self.trend.append((t, hz, db))
                    self.status.update(
                        mic=True,
                        db=db,
                        hz=hz,
                        median=ref,
                        calibrated=len(self.pitches),
                        quiet=0 if quiet is None else t + 100 - quiet,
                        blocks=self.status["blocks"] + 1,
                        audio_ms=t + 100,
                    )
                    if (
                        ref
                        and hz
                        and hz > 1.25 * ref
                        and len(self.trend) >= 3
                        and self.trend[-1][0] - self.trend[-3][0] <= 220
                        and all(
                            f and 1.15 * ref < f < 1.85 * ref
                            for _, f, _ in list(self.trend)[-3:]
                        )
                    ):
                        self.event(t, "Pitch increase", f"{hz:.0f} Hz")
        except Exception as exc:
            self.fail("Audio failed · " + type(exc).__name__)
        finally:
            self.enqueue(self.segmenter.finish())
            self.audio_done.set()

    def speech_loop(self):
        from .scope import adjacent_repeat, repetitions
        from .personal import voice_sample
        from .speech_checks import assess_segment, mark_turn
        from .studio_engine import words_for, split_groups

        try:
            from faster_whisper import WhisperModel

            name = self.opts.get("model", "small")
            local = MODEL / ("whisper-" + name)
            model = WhisperModel(
                str(local) if local.is_dir() else name,
                device="cpu",
                compute_type="int8",
                local_files_only=True,
                cpu_threads=4,
            )
            self.status["asr"] = "Ready"
            while not self.exit.is_set():
                try:
                    t, x = self.speech_q.get(timeout=0.2)
                except Empty:
                    if self.audio_done.is_set():
                        break
                    continue
                self.status["asr"] = "Transcribing"
                segments, _ = model.transcribe(
                    x,
                    language="pt" if self.demo else self.opts.get("language", "en"),
                    beam_size=2,
                    temperature=0.0,
                    max_new_tokens=min(200, 24 + int(16 * len(x) / 16000)),
                    condition_on_previous_text=False,
                    vad_filter=True,
                    word_timestamps=True,
                    vad_parameters={
                        "min_silence_duration_ms": 320,
                        "min_speech_duration_ms": 140,
                    },
                )
                for s in segments:
                    if not usable_segment(s, len(x) / 16000):
                        self.status["filtered"] += 1
                        continue
                    native = [
                        dict(word=w.word.strip(), start=w.start, end=w.end)
                        for w in (s.words or [])
                    ]
                    words = words_for(
                        dict(
                            start=s.start, end=s.end, text=s.text.strip(), native=native
                        ),
                        [],
                    )
                    for w in words:
                        w["start_ms"] += t
                        w["end_ms"] += t
                    reasons = assess_segment(
                        s, words, "pt" if self.demo else self.opts.get("language", "en")
                    )
                    for turn in split_groups([words]):
                        mark_turn(turn, reasons)
                        if not turn.get("uncertain"):
                            first = max(0, (turn["start_ms"] - t) * 16)
                            last = max(0, (turn["end_ms"] - t) * 16)
                            turn["personal"] = voice_sample(x[first:last])
                        with self.lock:
                            pair = adjacent_repeat(
                                self.turns[-1] if self.turns else None, turn
                            )
                            self.turns.append(turn)
                            hits = repetitions([turn])
                            if pair:
                                hits.append(pair)
                            for hit in hits:
                                self.event(
                                    hit["at"],
                                    hit["label"],
                                    hit["value"] + " · " + hit["detail"],
                                    0,
                                )
                self.status["asr"] = "Ready"
        except Exception as exc:
            self.status["asr"] = "Unavailable · " + type(exc).__name__
        finally:
            self.speech_done.set()

    def sync_loop(self):
        try:
            from .stream_models import ActiveVoice

            detector = ActiveVoice()
            self.status["av"] = "Waiting for face and speech"
            while not self.halt.is_set():
                try:
                    points = self.sync_q.get(timeout=0.2)
                except Empty:
                    continue
                a = points[0][0]
                # Alinhar o trecho de áudio e amostrar a imagem mais próxima a cada 40 ms.
                indexes = np.asarray([t for t, _ in points])
                if len(points) < 13 or np.diff(indexes).max() > 145:
                    continue
                count = (indexes[-1] - a) // 40 + 1
                if count < 25:
                    continue
                with self.lock:
                    if (
                        not self.blocks
                        or self.blocks[-1][0] + 100 < a + count * 40 - 150
                    ):
                        continue
                    samples = audio_window(list(self.blocks)[-40:], a, a + count * 40)
                crops = [
                    points[int(np.argmin(abs(indexes - t)))][1]
                    for t in range(a, a + count * 40, 40)
                ]
                score = detector.predict(crops, samples)
                with self.lock:
                    self.sync.append((a, int(indexes[-1]), score))
                    if a >= self.face_since:
                        self.status.update(
                            talk=score, talk_ms=int(indexes[-1]), av="TalkNet"
                        )
        except Exception as exc:
            self.status["av"] = "Unavailable · " + type(exc).__name__

    def feed_audio(self, ms, x):
        if not push_latest(self.audio_q, (ms, x)):
            self.status["missed"] += 1

    def capture(self):
        import cv2
        import sounddevice as sd

        cap = stream = media = None
        try:
            from .stream_models import Vision

            with Vision() as vision:
                if self.halt.is_set():
                    return
                self.status["phase"] = (
                    "Opening devices" if not self.demo else "Loading public clip"
                )
                if self.demo:
                    media, track = public_clip()
                    video = iter(media.decode(video=0))
                else:
                    index = self.opts["camera"]
                    for backend in (cv2.CAP_DSHOW, cv2.CAP_MSMF):
                        if self.halt.is_set():
                            return
                        cap = cv2.VideoCapture(index, backend)
                        if cap.isOpened():
                            break
                        cap.release()
                    if not cap.isOpened():
                        self.fail(
                            "Camera unavailable. Check the selected camera and Windows permissions."
                        )
                        return
                    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                    cap.set(cv2.CAP_PROP_FPS, 25)
                    next_ms = [None]

                    def callback(data, n, info, status):
                        if self.halt.is_set():
                            raise sd.CallbackStop
                        if status:
                            self.status["missed"] += 1
                        stamp = max(0, self.now() - round(n / 16))
                        if (
                            next_ms[0] is None
                            or status
                            or abs(stamp - next_ms[0]) > 220
                        ):
                            next_ms[0] = stamp
                        self.feed_audio(next_ms[0], data[:, 0].copy())
                        next_ms[0] += round(n / 16)

                    stream = sd.InputStream(
                        device=self.opts.get("mic"),
                        channels=1,
                        samplerate=16000,
                        dtype="float32",
                        blocksize=BLOCK,
                        callback=callback,
                    )
                if self.halt.is_set():
                    return
                self.start_time = clock()
                if stream is not None:
                    stream.start()
                self.status["phase"] = "Demo" if self.demo else "Live"
                audio_index = 0
                while not self.halt.is_set():
                    if self.demo:
                        f = next(video, None)
                        if f is None:
                            self.status["phase"] = "Demo complete"
                            self.halt.set()
                            break
                        ms = round(f.time * 1000)
                        if self.halt.wait(max(0, (ms - self.now()) / 1000)):
                            break
                        while (
                            audio_index + BLOCK <= len(track)
                            and audio_index // 16 <= ms
                        ):
                            self.feed_audio(
                                audio_index // 16,
                                track[audio_index : audio_index + BLOCK],
                            )
                            audio_index += BLOCK
                        if self.now() - ms > 90 and ms < 29950:
                            continue
                        frame = cv2.resize(f.to_ndarray(format="bgr24"), (640, 360))
                    else:
                        ok, frame = cap.read()
                        ms = self.now()
                        if not ok:
                            raise RuntimeError("Camera disconnected")
                        if ms > 4000 and (
                            not stream.active
                            or ms - self.status.get("audio_ms", 0) > 2500
                        ):
                            self.fail("Microphone stopped sending samples.")
                            break
                    view = vision.inspect(frame, ms)
                    if view.pop("batch", None):
                        push_latest(self.sync_q, vision.batch)
                    ok, jpeg = cv2.imencode(
                        ".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 75]
                    )
                    if not ok:
                        continue
                    marks = view["face"]
                    self.fps.append(self.now())
                    with self.lock:
                        for label, value in self.reference.sample(ms, view):
                            self.event(ms, label, value, 3200)
                        self.status.update(
                            visual_samples=len(self.reference.rows),
                            visual_ref=self.reference.values,
                        )
                        self.events.extend(self.motion.observe(ms, view))
                        if not marks or view.get("changed"):
                            self.face_since = ms
                            self.status.update(talk=None, talk_ms=None)
                        for records, field in (
                            (self.events, "at"),
                            (self.turns, "end_ms"),
                        ):
                            while records and records[0][field] < ms - WINDOW:
                                records.popleft()
                        self.frames.append((ms, jpeg.tobytes(), marks, view["jaw"]))
                        self.status.update(
                            view,
                            frames=self.status["frames"] + 1,
                            ms=ms,
                            rate=round(
                                (len(self.fps) - 1)
                                * 1000
                                / max(1, self.fps[-1] - self.fps[0]),
                                1,
                            ),
                        )
                        while self.frames and ms - self.frames[0][0] > WINDOW:
                            self.frames.popleft()
        except sd.PortAudioError:
            self.fail(
                "Microphone unavailable. Select another input or check audio permissions."
            )
        except Exception as exc:
            self.fail("Capture failed · " + type(exc).__name__)
        finally:
            if stream is not None:
                try:
                    stream.abort()
                    stream.close()
                except Exception:
                    pass
            if cap is not None:
                cap.release()
            if media is not None:
                media.close()
            self.halt.set()
            self.status["released"] = True

    def snapshot(self):
        with self.lock:
            out = dict(self.status)
            out.update(
                events=list(self.events)[-12:],
                trend=list(self.trend),
                turns=[
                    {
                        k: t.get(k)
                        for k in (
                            "text",
                            "start_ms",
                            "end_ms",
                            "voice",
                            "uncertain",
                            "personal",
                            "checks",
                        )
                    }
                    for t in list(self.turns)[-24:]
                ],
                uptime=round(clock() - self.origin, 1),
                pending=self.speech_q.qsize(),
            )
            if self.frames:
                out["jpg"] = base64.b64encode(self.frames[-1][1]).decode()
            if (
                not out.get("face")
                or out.get("talk_ms") is None
                or out.get("ms", 0) - out["talk_ms"] > 3500
            ):
                out["talk"] = None
        return out

    def start(self):
        self.spawn(self.audio_loop)
        self.camera = self.spawn(self.capture)
        self.spawn(self.speech_loop)
        self.spawn(self.sync_loop)

    def stop(self, review=False):
        self.halt.set()
        self.camera.join(4)
        if self.camera.is_alive():
            raise TimeoutError
        if review:
            self.audio_done.wait(2)
            self.speech_done.wait(18)
        self.exit.set()
