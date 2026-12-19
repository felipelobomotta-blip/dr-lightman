from pathlib import Path
from types import SimpleNamespace
import unittest
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from lightman.speech_checks import assess_segment, mark_turn, word_reason
from lightman.studio_engine import split_groups
from lightman.stream_session import Session


class SpeechChecks(unittest.TestCase):
    def test_number_or_negation_is_consequential(self):
        for text in ["09:30", "twelve", "2nd", "not", "didn’t", "R$25"]:
            self.assertIsNotNone(word_reason(text, 0.65, "en"))
        for text in ["três", "nunca", "não", "19h", "nenhuma"]:
            self.assertIsNotNone(word_reason(text, 0.65, "pt"))

    def test_language_specific_no(self):
        self.assertIsNone(word_reason("no", 0.55, "pt"))
        self.assertEqual(word_reason("no", 0.55, "en"), "check negation")

    def test_missing_scores(self):
        for p in (None, -1, 1.1, float("nan"), float("inf")):
            self.assertEqual(word_reason("yes", p, "en"), "missing word score")

    def test_clear_words_remain_available(self):
        self.assertIsNone(word_reason("day", 0.45, "en"))
        self.assertIsNone(word_reason("twenty", 0.81, "en"))
        self.assertEqual(word_reason("science", 0.2, "en"), "unclear word")

    def test_only_affected_turn_is_flagged(self):
        raw = [
            SimpleNamespace(word=" Yes.", probability=0.99),
            SimpleNamespace(word=" Eight.", probability=0.67),
        ]
        segment = SimpleNamespace(words=raw, avg_logprob=-0.15, no_speech_prob=0.01)
        words = [
            dict(
                text=w.word.strip(),
                origin="Whisper",
                start_ms=i * 900,
                end_ms=i * 900 + 300,
            )
            for i, w in enumerate(raw)
        ]
        reasons = assess_segment(segment, words, "en")
        turns = [mark_turn(turn, reasons) for turn in split_groups([words])]
        self.assertFalse(turns[0]["uncertain"])
        self.assertEqual(turns[1]["checks"], ["check number"])
        session = Session({"demo": True})
        session.turns.extend(turns)
        self.assertEqual(session.snapshot()["turns"][1]["checks"], ["check number"])

    def test_alignment_failure(self):
        s = SimpleNamespace(words=[], avg_logprob=-0.4, no_speech_prob=0)
        self.assertIn(
            "no word alignment",
            assess_segment(s, [dict(text="at eight", origin="Trecho")], "en"),
        )

    def test_doubtful_segment_remains_doubtful(self):
        w = SimpleNamespace(word="clear", probability=0.99)
        s = SimpleNamespace(words=[w], avg_logprob=-0.9, no_speech_prob=0.5)
        words = [dict(text="clear", origin="Whisper")]
        self.assertEqual(len(assess_segment(s, words, "en")), 2)
