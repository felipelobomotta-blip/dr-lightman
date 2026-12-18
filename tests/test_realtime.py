"""Regressões da captura. Não abre os dispositivos físicos."""

import base64
from email.message import Message
import io
import json
from pathlib import Path
from queue import Queue
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import av
import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from lightman.stream_hub import Hub, validate, handle, hub
from lightman.stream_session import (
    Session,
    Segmenter,
    BriefMotion,
    audio_window,
    push_latest,
)
from lightman.stream_review import review, resample

ZERO = np.zeros(1600, np.float32)
LOUD = np.full(1600, 0.3, np.float32)


class LocalOnly(unittest.TestCase):
    def test_options(self):
        self.assertEqual(
            validate({}), dict(camera=0, mic=None, demo=False, model="small", language="en")
        )
        for bad in (
            dict(camera=True),
            dict(camera=-1),
            dict(mic=-1),
            dict(demo=1),
            dict(camera=10),
            dict(mic="2"),
            dict(model="file"),
        ):
            with self.assertRaises(ValueError):
                validate(bad)

    def test_other_tab(self):
        instance = Hub()
        instance.key = "first"
        for op in ("state", "calibrate", "stop", "review"):
            self.assertEqual(instance.call(op, {"key": "second"})[0], 403)
        self.assertEqual(instance.key, "first")

    def test_idle_ends_worker(self):
        instance = Hub()
        instance.key = "first"
        instance.proc = Mock()
        instance.proc.is_alive.side_effect = [True, True]
        proc = instance.proc
        with (
            patch("lightman.stream_hub.time.sleep"),
            patch("lightman.stream_hub.time.monotonic", return_value=13),
        ):
            instance.watch("first")
        proc.terminate.assert_called_once()
        self.assertIsNone(instance.key)
        self.assertIsNone(instance.proc)

    def test_reject_non_local_and_foreign_origins(self):
        for name, value in [
            ("Origin", "https://example.org"),
            ("Origin", "null"),
            ("Host", "other:8111"),
            ("Sec-Fetch-Site", "cross-site"),
            ("Content-Type", "text/plain"),
            ("X-Lightman", ""),
        ]:
            headers = Message()
            for k, v in {
                "Host": "127.0.0.1:8111",
                "Origin": "http://127.0.0.1:8111",
                "X-Lightman": "live",
                "Content-Type": "application/json",
                "Sec-Fetch-Site": "same-origin",
            }.items():
                headers[k] = v
            headers.replace_header(name, value)
            handler = SimpleNamespace(
                server=SimpleNamespace(server_port=8111),
                client_address=("127.0.0.1", 123),
                headers=headers,
                _send_json=Mock(),
            )
            with patch.object(hub, "call") as op:
                handle(handler)
                op.assert_not_called()
            self.assertEqual(handler._send_json.call_args.args[1], 403)


class Timeline(unittest.TestCase):
    def test_edges_and_missing_audio(self):
        out = audio_window([(20, LOUD), (220, LOUD)], 70, 270)
        self.assertEqual(len(out), 3200)
        np.testing.assert_array_equal(out, np.r_[LOUD[:800], ZERO, LOUD[:800]])

    def test_rolling_limit(self):
        s = Session(validate({}))
        for i in range(530):
            s.blocks.append((100 * i, ZERO))
        self.assertEqual(s.blocks[0][0], 8000)
        self.assertEqual(len(s.blocks), 450)

    def test_silence_and_pause(self):
        seg = Segmenter()
        for n, x in enumerate([ZERO] * 15 + [LOUD] * 3 + [ZERO] * 5):
            result = seg.add(n * 100, x)
        self.assertEqual(result[0], 1300)
        self.assertEqual(len(result[1]), 16000)
        self.assertIsNone(seg.finish())

    def test_continuous_and_gap(self):
        seg = Segmenter()
        for i in range(60):
            result = seg.add(i * 100, LOUD)
        self.assertEqual(len(result[1]), 96000)
        for i in range(9):
            seg.add(6000 + i * 100, LOUD)
        seg.add(8400, LOUD)
        self.assertIsNone(seg.finish())

    def test_keep_newest_when_overloaded(self):
        q = Queue(1)
        self.assertTrue(push_latest(q, 1))
        self.assertFalse(push_latest(q, 2))
        self.assertEqual(q.get_nowait(), 2)

    def test_stale_sync_hidden(self):
        session = Session(validate({}))
        session.status.update(talk=1, talk_ms=200, face=[1], ms=4200)
        self.assertIsNone(session.snapshot()["talk"])
        session.status.update(ms=650, face=None)
        self.assertIsNone(session.snapshot()["talk"])

    def test_nearest_frames(self):
        point = list(resample([(20,), (90,), (520,)], 20, 500))
        self.assertEqual(point[1], (40, (90,), 30))
        self.assertGreater(point[7][2], 160)


class Movement(unittest.TestCase):
    def feed(self, signal):
        detector = BriefMotion()
        hits = []
        for i, value in enumerate([0.04] * 15 + signal):
            view = dict(
                face=[1] if value is not None else None,
                blink=0.02,
                brow=value,
                smile=0.01,
            )
            hits.extend(detector.observe(i * 40, view))
        return hits

    def test_peak_and_recovery(self):
        (hit,) = self.feed([0.3, 0.52, 0.45, 0.09])
        self.assertEqual((hit["onset"], hit["at"], hit["end"]), (600, 640, 720))

    def test_not_a_short_motion(self):
        for values in (
            [0.60, 0.04],
            [0.6, 0.7, None, 0.04],
            [0.60] * 18 + [0.04],
            [0.3, 0.5, 0.6],
        ):
            self.assertFalse(self.feed(values))

    def test_only_confirmed_same_speaker_answers_are_compared(self):
        from lightman.studio_engine import make_turn

        s = Session(validate(dict(demo=True)))
        s.speech_done.set()
        s.frames.extend([(0, b"", None, None), (3960, b"", None, None)])
        s.blocks.extend([(0, ZERO), (3900, ZERO)])
        for i, text in enumerate(
            [
                "Quando você chegou ao galpão?",
                "Eu cheguei ao galpão às oito e meia da manhã.",
                "Que horas eram quando você chegou ao galpão?",
                "Eu cheguei ao galpão às 09:30.",
            ]
        ):
            s.turns.append(
                make_turn(
                    [
                        dict(
                            start_ms=i * 1000,
                            end_ms=i * 1000 + 900,
                            text=text,
                            origin="Whisper",
                        )
                    ]
                )
            )
        roles = {"0-900": "P", "1000-1900": "R:1", "2000-2900": "P", "3000-3900": "R:1"}
        with patch("lightman.stream_review.mux", return_value=(b"", [])):

            def payload():
                return json.loads(
                    review(s, roles)
                    .split("const data=", 1)[1]
                    .split(";\nconst $=", 1)[0]
                )

            self.assertTrue(payload()["pairs"])
            roles["3000-3900"] = "R:2"
            self.assertFalse(payload()["pairs"])
            del roles["3000-3900"]
            self.assertEqual(payload()["turns"][-1]["voice"], "?")

    def test_silent_review_and_event_offsets(self):
        s = Session(validate(dict(demo=True)))
        s.speech_done.set()
        with self.assertRaises(ValueError):
            review(s)
        img = cv2.imencode(".jpg", np.zeros((120, 160, 3), np.uint8))[1].tobytes()
        for i in range(45):
            s.frames.append((1000 + 40 * i, img, None, None))
        for i in range(18):
            s.blocks.append((1000 + 100 * i, ZERO))
        s.events.extend(self.feed([0.3, 0.52, 0.45, 0.09]))
        s.events.append(
            dict(
                kind="motion",
                onset=1440,
                at=1520,
                end=1600,
                label="Eyelids",
                value="160 ms",
                detail="Teste",
            )
        )
        data = json.loads(
            review(s).split("const data=", 1)[1].split(";\nconst $=", 1)[0]
        )
        self.assertEqual(data["turns"], [])
        self.assertTrue(data["live"])
        self.assertEqual(
            [e["at"] for e in data["scope"]["events"] if e["kind"] == "motion"], [520]
        )
        raw = base64.b64decode(data["sound"].split(",")[1])
        with av.open(io.BytesIO(raw)) as container:
            self.assertEqual(len(container.streams.audio), 1)
            self.assertEqual(sum(1 for _ in container.decode(video=0)), 45)
        with av.open(io.BytesIO(raw)) as container:
            self.assertGreaterEqual(
                sum(f.samples for f in container.decode(audio=0)), 28800
            )


if __name__ == "__main__":
    unittest.main()
