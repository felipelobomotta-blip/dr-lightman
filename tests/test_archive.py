"""Real media integrity, review cues, English controls and false positive checks."""
from pathlib import Path
from types import SimpleNamespace
import base64
import hashlib
import io
import json
import sys
import unittest

import av
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "validation")]
from scripts.gallery import build, TAG
from lightman.scope import acoustic, adjacent_repeat, landmarks, repetitions
from lightman.stream_hub import validate
from lightman.stream_session import BriefMotion, Reference
from pairs import check


def phrase(text, ms=0):
    return {
        "words": [
            dict(
                text=w,
                origin="Whisper",
                start_ms=ms + i * 200,
                end_ms=ms + i * 200 + 180,
            )
            for i, w in enumerate(text.split())
        ]
    }


class Archive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = (ROOT / "docs/gallery.html").read_text(encoding="utf8")
        cls.clips = json.loads(cls.page.split(TAG)[1].split("</script>")[0])

    def test_gallery_is_current(self):
        self.assertEqual(self.page, build())
        self.assertEqual(set(self.clips), {"kennedy", "armstrong", "reagan"})

    def test_portable_download(self):
        payload = json.loads(build(True).split(TAG)[1].split("</script>")[0])
        for key, clip in payload.items():
            raw = base64.b64decode(clip["src"].split(",")[1], validate=True)
            self.assertEqual(hashlib.sha256(raw).hexdigest(), clip["sha256"])
            with av.open(io.BytesIO(raw)) as media:
                self.assertEqual(len(media.streams.audio), 1)
                self.assertEqual(len(media.streams.video), int(key != "armstrong"))
                self.assertAlmostEqual(
                    media.duration / av.time_base, clip["seconds"], delta=0.08
                )
                self.assertGreater(next(media.decode(audio=0)).samples, 0)

    def test_positions_are_in_clip(self):
        for item in self.clips.values():
            self.assertAlmostEqual(
                len(item["samples"]) / 25, item["seconds"], delta=0.041
            )
            for a, b, text in item["words"]:
                self.assertTrue(text and 0 <= a <= b <= item["seconds"] + 0.05)
            for turn in item["segmented"]:
                self.assertTrue(0 <= turn["start_ms"] < item["seconds"] * 1000)

    def test_word_replay_positions(self):
        marked = []
        for item in self.clips.values():
            for turn in item["segmented"]:
                for word in turn["review_words"]:
                    self.assertTrue(turn["check_audio"])
                    self.assertGreaterEqual(word["start_ms"], turn["start_ms"])
                    self.assertLessEqual(word["end_ms"], turn["end_ms"])
                    self.assertLess(word["start_ms"], word["end_ms"])
                    marked.append(word["text"].lower())
        self.assertIn("science", marked)
        self.assertIn("not", marked)

    def test_camera_cut(self):
        rows = self.clips["reagan"]["samples"]
        self.assertTrue(all(len(row) == 4 for row in rows[:250]))
        self.assertTrue(all(len(row) == 2 for row in rows[325:]))

    def test_radio_has_no_face(self):
        sample = self.clips["armstrong"]
        self.assertTrue(all(len(row) == 2 for row in sample["samples"]))
        self.assertTrue(sample["segmented"][0]["check_audio"])
        self.assertLess(
            sample["segmented"][0]["start_ms"], sample["words"][0][0] * 1000
        )

    def test_long_phrase_in_archive(self):
        data = self.clips["kennedy"]
        self.assertEqual(
            data["markers"], [{"start_ms": 400, "label": "Repeated phrase"}]
        )
        words = [
            dict(
                start_ms=round(a * 1000),
                end_ms=round(b * 1000),
                text=w,
                origin="Whisper",
            )
            for a, b, w in data["words"]
        ]
        hit = repetitions([dict(words=words)])[0]
        self.assertEqual(hit["value"], "2×")
        self.assertIn("we choose to go to the moon", hit["detail"])
        self.assertLess(hit["end"], 5000)


class SignalChecks(unittest.TestCase):
    def test_languages(self):
        self.assertEqual(validate({})["language"], "en")
        self.assertEqual(validate({"language": "pt"})["language"], "pt")
        self.assertEqual(validate({"demo": True, "language": "en"})["language"], "pt")
        for lang in (None, 2, [], "pt-BR", "fr"):
            with self.assertRaises(ValueError):
                validate({"language": lang})

    def test_silence(self):
        frames, gaps = acoustic(np.zeros(16000))
        self.assertEqual(gaps, [])
        self.assertTrue(all(hz is None for hz, db in frames))

    def test_reference_tones(self):
        for hz in (87, 110, 160, 220, 300):
            t = np.arange(16000) / 16000
            frames, _ = acoustic(0.2 * np.sin(2 * np.pi * hz * t))
            valid = [f for f, _ in frames if f]
            self.assertGreaterEqual(len(valid), 22)
            self.assertAlmostEqual(float(np.median(valid)), hz, delta=1)

    def test_noise_does_not_produce_a_pitch(self):
        frames, _ = acoustic(np.random.default_rng(83).normal(0, 0.2, 48000))
        self.assertTrue(all(hz is None for hz, db in frames))

    def test_internal_pause(self):
        frames, quiet = acoustic(
            np.r_[np.ones(8000) * 0.1, np.zeros(8000), np.ones(8000) * 0.1]
        )
        self.assertEqual(quiet, [[500, 1000]])

    def test_tilt_and_lip_gap(self):
        points = [SimpleNamespace(x=0.5, y=0.5) for _ in range(478)]
        points[33].x, points[263].x = 0.3, 0.7
        points[263].y, points[14].y = 0.6, 0.54
        tilt, gap, *_ = landmarks(points, 500, 500)
        self.assertAlmostEqual(tilt, 14.0, delta=0.1)
        self.assertAlmostEqual(gap, 9.7, delta=0.1)
        points[33].x = points[263].x
        self.assertIsNone(landmarks(points, 500, 500))

    def test_short_spike_does_not_survive(self):
        for channel in ("blink", "brow", "smile"):
            detector = BriefMotion()
            for i in range(22):
                view = dict(face=[1, 1], blink=0, brow=0, smile=0)
                view[channel] = float(i == 16)
                self.assertFalse(detector.observe(i * 40, view))

    def test_face_switch_drops_baseline(self):
        ref = Reference()
        for ms in range(0, 4400, 100):
            ref.sample(ms, {"face": [0, 2]})
        self.assertFalse(ref.sample(4400, {"face": [30, 34], "changed": True}))
        self.assertIsNone(ref.values)

    def test_repeated_clause_across_turns(self):
        a = phrase("We choose to go to the moon.")
        b = phrase("WE choose to go to the moon!", 1600)
        self.assertEqual(adjacent_repeat(a, b)["label"], "Repeated phrase")
        b["uncertain"] = True
        self.assertFalse(adjacent_repeat(a, b))

    def test_repeat_guardrails(self):
        for ms in (300, 3000):
            self.assertFalse(
                adjacent_repeat(phrase("Come back"), phrase("come back", ms))
            )
        item = phrase("Come back come back")
        item["words"][1]["origin"] = "manual"
        self.assertFalse(repetitions([item]))
        self.assertFalse(repetitions([dict(phrase("yes yes"), uncertain=True)]))
        self.assertEqual(repetitions([phrase("yes yes yes yes")])[0]["value"], "4×")


class EnglishPairs(unittest.TestCase):
    pass


A = "I arrived at the warehouse at 08:30."
B = "I arrived at the warehouse at 09:30."
cases = [
    (True, A, B),
    (True, A, "I arrived at the warehouse at 9:30 AM."),
    (
        True,
        "I arrived at the warehouse at 8 am.",
        "I arrived at the warehouse at 8 pm.",
    ),
    (True, "I did sign the agreement.", "I did not sign the agreement."),
    (False, A, A),
    (False, A, B, "R:2"),
    (False, A, B, "?"),
    (False, A, B.replace("warehouse", "store")),
    (False, A, "Maybe " + B),
    (False, A, "Actually " + B),
    (False, A, "I think " + B),
    (False, A, B.replace("09:30", "around 09:30")),
    (False, A, B.replace(".", "?")),
    (False, A, "I arrived at the warehouse at 8:30 AM."),
    (False, A, "I arrived at the warehouse at 20:30."),
    (False, A, B.replace("09:30", "27:00")),
    (False, A, B.replace("09:30", "09:77")),
    (False, A, B.replace("09:30", "14 pm")),
    (False, A, B.replace("09:30", "9 AM or 10 AM")),
    (
        False,
        A,
        B,
        "R:1",
        "When did you arrive on Friday?",
        "When did you arrive on Saturday?",
    ),
]


def comparison(expected, *args):
    def test(self):
        self.assertEqual(check(*args), expected)

    return test


for i, row in enumerate(cases):
    setattr(EnglishPairs, f"test_english_pair_{i:02d}", comparison(*row))
