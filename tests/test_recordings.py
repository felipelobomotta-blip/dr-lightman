import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from lightman.quote import corroborate
from validation.align_recordings import offset
from validation.score_recordings import evaluate, paired, timing


class QuoteReview(unittest.TestCase):
    def test_two_local_readings_required(self):
        pair = [7, 8]
        self.assertEqual(corroborate("seven items", "7 things", pair), "A")
        self.assertIsNone(corroborate("17", "7", pair))
        self.assertIsNone(corroborate("7.5", "7", pair))
        self.assertIsNone(corroborate("seven or eight", "7", pair))
        self.assertIsNone(corroborate("7", "", pair))
        self.assertIsNone(corroborate("7", "8", pair))
        with self.assertRaises(ValueError):
            corroborate("7", "7", [7, 7])

    def test_masked_offset(self):
        phrase = "the spacecraft successfully deployed its antenna"
        ref = [(10, 15, phrase), (40, 42, "The value is 400")]
        self.assertTrue(15 < offset(ref, phrase, 40, 42, 90) < 35)
        self.assertIsNone(offset(ref + [ref[0]], phrase, 40, 42, 90))
        self.assertIsNone(offset(ref, "The value is 400", 40, 42, 90))
        self.assertIsNone(offset(ref, phrase, 40, 42, 50))

    def test_identical_date_is_one_block(self):
        row = dict(day="2020-01-20", key="B", astra="A", local="B")
        score = paired([row] * 9)
        self.assertLess(score["mcnemar"], 0.05)
        self.assertEqual(score["day_p"], 1.0)
        self.assertFalse(score["supported"])

    def test_replay(self):
        data = json.loads((ROOT / "validation/recording-readings.json").read_bytes())
        self.assertEqual(
            evaluate(data),
            json.loads((ROOT / "reports/recordings-v24.json").read_bytes()),
        )
        self.assertEqual(
            timing(data), json.loads((ROOT / "reports/timing-v24.json").read_bytes())
        )
        self.assertEqual(sum(r["frames"] for r in data), 2865517)
        self.assertTrue(all(abs(r["end_us"] / 1e6 - r["seconds"]) < 1 for r in data))
        with self.assertRaises(ValueError):
            evaluate(data[:-1])
        with self.assertRaises(ValueError):
            evaluate([*data[:-1], dict(data[-1], asset=data[0]["asset"])])
