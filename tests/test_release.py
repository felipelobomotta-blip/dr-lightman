"""Regression coverage for transcription, calibrated markers and context."""

import sys
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "validation")]
from lightman.stream_session import Reference, Session, usable_segment, Segmenter
from lightman.stream_review import review
from lightman.studio_engine import make_turn
from pairs import check, CONTROLS, POSITIVES
from compare_asr import compare
import numpy as np
import json


class Quality(unittest.TestCase):
    def test_ordinary_repeat(self):
        seg = SimpleNamespace(
            text="eu eu estava na loja",
            start=0,
            end=1.4,
            no_speech_prob=0.1,
            avg_logprob=-0.3,
        )
        self.assertTrue(usable_segment(seg, 2))
        seg.text = "foi " * 30
        self.assertFalse(usable_segment(seg, 6))

    def test_implausible_or_empty(self):
        for text, end, silence, logp in [
            ("", 1, 0.3, -0.2),
            ("Olá", 0.0, 0.1, -0.5),
            ("Oi", 1, 0.92, -0.1),
            ("Olá", 3, 0.1, -2),
            ("a b c d e f g h i j k", 0.1, 0.1, -0.3),
        ]:
            seg = SimpleNamespace(
                text=text, start=0, end=end, no_speech_prob=silence, avg_logprob=logp
            )
            self.assertFalse(usable_segment(seg, 4))

    def test_context_window(self):
        x = np.ones(1600, np.float32)
        seg = Segmenter(90)
        for i in range(89):
            self.assertIsNone(seg.add(i * 100, x))
        self.assertEqual(len(seg.add(8900, x)[1]), 144000)

    def test_partial_or_doubtful_transcript_is_unassigned(self):
        session = Session({"demo": True})
        session.speech_done.set()
        session.frames.extend([(0, b"", None, None), (1960, b"", None, None)])
        session.blocks.extend(
            [(0, np.zeros(1600, np.float32)), (1900, np.zeros(1600, np.float32))]
        )
        turn = make_turn(
            [dict(start_ms=100, end_ms=820, text="Eu fui.", origin="Whisper")]
        )
        turn["uncertain"] = True
        session.turns.append(turn)
        with (
            patch("lightman.stream_review.mux", return_value=(b"", [])),
            patch("lightman.stream_review.voice_groups"),
        ):
            page = review(session, {"100-820": "R:1"})
        d = json.loads(page.split("const data=")[1].split(";\nconst $=")[0])
        self.assertEqual(d["turns"][0]["role"], "?")
        self.assertTrue(d["turns"][0]["uncertain"])
        self.assertFalse(d["pairs"])

    def test_paired_samples(self):
        summary = compare()
        self.assertEqual(summary["recordings"], 30)
        self.assertEqual(summary["totals"][0], 2691)
        self.assertGreater(summary["improvement_pp"], 10)


class Calibration(unittest.TestCase):
    def setUp(self):
        self.ref = Reference()
        for i in range(40):
            self.assertEqual(self.ref.sample(100 * i, dict(face=[12, 20])), [])

    def test_sustained_change(self):
        self.assertFalse(self.ref.sample(4000, dict(face=[12, 20])))
        for t in (4100, 4200):
            self.assertFalse(self.ref.sample(t, dict(face=[23, 36])))
        self.assertEqual(len(self.ref.sample(4300, dict(face=[23, 36]))), 2)
        self.assertFalse(self.ref.sample(4400, dict(face=[23, 36])))

    def test_gaps_and_switches(self):
        self.ref.sample(4700, dict(face=[15, 22]))
        self.assertIsNone(self.ref.values)
        self.ref.sample(4800, dict(face=[20, 30], changed=True))
        self.assertEqual(len(self.ref.rows), 1)

    def test_reset(self):
        s = Session({"demo": True})
        s.pitches.extend([125] * 50)
        s.reference = self.ref
        s.recalibrate()
        self.assertFalse(s.pitches)
        self.assertIsNone(s.reference.values)


class ContextCases(unittest.TestCase):
    def test_next_period(self):
        self.assertFalse(
            check(
                "Não fui ao mercado.",
                "Fui ao mercado.",
                "R:1",
                "Onde estava?",
                "E depois?",
            )
        )

    def test_continuation(self):
        self.assertTrue(
            check(
                "Cheguei à loja às 14h.",
                "Cheguei à loja às 17h.",
                "R:1",
                "Quando chegou?",
            )
        )


def case(row, expected):
    def test(self):
        self.assertEqual(check(*row), expected, row)

    return test


for label, rows, expected in [
    ("control", CONTROLS, False),
    ("difference", POSITIVES, True),
]:
    for n, row in enumerate(rows, 1):
        setattr(ContextCases, f"test_{label}_{n:02d}", case(row, expected))
