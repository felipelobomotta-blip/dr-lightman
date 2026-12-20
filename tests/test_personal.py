"""Synthetic, nonidentifying checks for speaker-relative measurement."""
import json
import sys
import unittest
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "validation"))
from lightman.personal import fuse_pair, movement, voice_sample
from polly_features import changes, visual
from polly_packets import eligible


class SpeakerTests(unittest.TestCase):
    def test_short_quiet_invalid_windows(self):
        for v in (np.zeros(1200), np.zeros(16000), np.full(16000, np.nan)):
            self.assertIsNone(voice_sample(v))

    def test_octave_and_direction(self):
        scale = np.arange(32000) / 16000
        a, b = [voice_sample(0.2 * np.sin(2 * np.pi * f * scale)) for f in (130, 260)]
        self.assertAlmostEqual(movement(a, b)[0], 12, delta=0.1)
        self.assertAlmostEqual(movement(b, a)[0], -12, delta=0.1)

    def test_no_future_baseline(self):
        a = voice_sample(0.2 * np.sin(2 * np.pi * 160 * np.arange(32000) / 16000))
        self.assertEqual(changes([None, a, a, a]), [])
        self.assertEqual(changes([a, None, a, a]), [[0.0] * 4, [0.0] * 4])

    def test_zero_or_multiple_faces_disabled(self):
        x = np.zeros((648, 864, 3), dtype="uint8")
        for faces in [[], [object(), object()]]:
            self.assertEqual(visual(x, lambda _: faces), [])

    def test_swapping_order_flips_score(self):
        for a, b in ((0.81, 0.12), (0.23, 0.2), (0.5, 0.75), (0.0, 0.9)):
            self.assertAlmostEqual(
                fuse_pair(a, b, 0.35) + fuse_pair(1 - a, 1 - b, 0.35), 1
            )
            self.assertLessEqual(abs(fuse_pair(a, b, 0.35) - a), 0.35)

    def test_extreme_predictions_preserved(self):
        self.assertEqual(fuse_pair(1.0, 0.0, 0.35), 1.0)
        self.assertEqual(fuse_pair(0.0, 1.0, 0.35), 0.0)
        self.assertAlmostEqual(fuse_pair(0.5, 0.9, 0.35), 0.64)
        for bad in (True, 2.0, np.nan, None, -0.1):
            with self.assertRaises(ValueError):
                fuse_pair(0.5, bad, 0.35)

    def test_reject_changed_catalog(self):
        with self.assertRaises(ValueError):
            eligible(b"subject_name,label")

    def test_counts_and_lock(self):
        data = json.loads((ROOT / "reports/personal-v20.json").read_text())
        self.assertIn(
            data["commitment"],
            (ROOT / "docs/personal-protocol.md").read_text(encoding="utf8"),
        )
        for key in [
            "primary",
            "unflagged",
            "usable_voice",
            "same_source",
            "extended_review",
        ]:
            row = data[key]
            for method in ["local", "language", "astra", "without_voice"]:
                delta = row["vs_" + method]
                self.assertEqual(
                    row["fusion"]["correct"] - row[method]["correct"],
                    delta["gained"] - delta["lost"],
                )
                self.assertEqual(
                    round(100 * row[method]["correct"] / row["pairs"], 2),
                    row[method]["accuracy"],
                )
        self.assertEqual(data["usable_voice"]["pairs"], data["paired_coverage"][1][0])
