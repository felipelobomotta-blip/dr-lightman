"""Checks use fictional declarations or aggregate research data only."""
import json
from pathlib import Path
import sys
import unittest
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from lightman.adaptive import AdaptiveFusion
from lightman.guarded import guarded
from validation.werewolf import partitions, records, target, prompt


class GateTests(unittest.TestCase):
    def test_guard_limits_local_influence(self):
        gate = AdaptiveFusion((-10.0, 0.0, 0.0, 0.0))
        for p in [0.0, 0.2, 0.5, 0.9, 1.0]:
            value, weight = guarded(gate, 1 - p, p, 0.8)
            self.assertLessEqual(weight, 0.4 * (1 - abs(2 * p - 1)))
            self.assertAlmostEqual(value, p + weight * (1 - 2 * p))
            if p in (0.0, 1.0):
                self.assertEqual(value, p)
        with self.assertRaises(ValueError):
            guarded(gate, 0.1, None, 0.5)

    def test_equal_weights(self):
        gate = AdaptiveFusion((0.0, 0.0, 0.0, 0.0))
        self.assertEqual(gate.combine(0.2, 0.8, 0.4), (0.5, 0.5))

    def test_weight_responds_to_evidence(self):
        gate = AdaptiveFusion((0.0, 1.0, -1.0, 0.5))
        for row in [(0.7, 0.9, 0.5), (0.6, 0.8, 0.5), (0.7, 0.8, 0.9)]:
            score, w = gate.combine(*row)
            self.assertGreater(w, gate.combine(0.7, 0.8, 0.5)[1])
            self.assertTrue(row[0] <= score <= row[1])

    def test_reject_corrupt(self):
        with self.assertRaises(ValueError):
            AdaptiveFusion((0.0, np.nan, 0.0, 1.0))
        gate = AdaptiveFusion((0.0, 1.0, -1.0, 0.0))
        for bad in (False, np.inf, np.nan, 1.1, -0.1, None, "0.5"):
            for n in range(3):
                x = [0.5] * 3
                x[n] = bad
                with self.assertRaises(ValueError):
                    gate.combine(*x)
        for invalid in ([0], [1, 1], [0, 2]):
            with self.assertRaises(ValueError):
                AdaptiveFusion.fit([0.1, 0.9], [0.9, 0.1], [1.0, 1.0], invalid)

    def test_calibration_learns_the_better_arm(self):
        a = [0.1, 0.9] * 10
        b = [0.9, 0.1] * 10
        q = [0.5] * 20
        y = [0, 1] * 10
        gate = AdaptiveFusion.fit(a, b, q, y)
        other = AdaptiveFusion.fit(b, a, q, y)
        self.assertLess(gate.combine(0.1, 0.9, 0.5)[1], 0.5)
        self.assertGreater(other.combine(0.9, 0.1, 0.5)[1], 0.5)
        self.assertEqual(gate, AdaptiveFusion.fit(a, b, q, y))


class ExtractionTests(unittest.TestCase):
    def setUp(self):
        self.game = dict(
            playerNames=["North", "South"],
            video_name="recording1",
            startRoles=["Seer", "Villager"],
            endRoles=["Villager", "Seer"],
            warning="N/A",
            Dialogue=[
                dict(
                    speaker="North",
                    timestamp="01:20",
                    utterance=t,
                    annotation=["Identity Declaration"],
                )
                for t in [
                    "If I was the robber, why?",
                    "I was the seer.",
                    "I was a hunter.",
                ]
            ],
        )

    def test_initial_card_only_and_redaction(self):
        (r,) = records([self.game], [0])
        self.assertEqual(r["role"], "seer")
        self.assertEqual(target(self.game, r), 0)
        original = prompt(r)
        self.game["startRoles"][0] = "Tanner"
        self.assertEqual(target(self.game, r), 1)
        self.assertEqual(prompt(records([self.game], [0])[0]), original)
        self.assertNotIn("hunter", original)
        self.assertNotIn("recording1", original)

    def test_ambiguous_seat_filtered(self):
        self.game["playerNames"][1] = "North"
        self.assertEqual(records([self.game], [0]), [])

    def test_source_overlap_rejected(self):
        other = dict(
            self.game,
            playerNames=["Mike", "South2"],
            Dialogue=[dict(self.game["Dialogue"][1], speaker="Mike")],
        )
        with self.assertRaises(ValueError):
            partitions([self.game, other])

    def test_followup(self):
        d = json.loads((ROOT / "reports/guarded-v19.json").read_text())
        self.assertIn(
            d["freeze"], (ROOT / "docs/card-followup.md").read_text(encoding="utf8")
        )
        self.assertLessEqual(d["local_weight_range"][1], 0.4)
        row = d["by_source"]
        self.assertEqual(row["n"], 44)
        self.assertEqual(row["groups"], 3)
        self.assertEqual(
            row["adaptive"]["correct"] - row["astra"]["correct"],
            row["vs_astra"]["gains"] - row["vs_astra"]["losses"],
        )

    def test_public_counts_reconcile(self):
        d = json.loads((ROOT / "reports/cards-v19.json").read_text())
        for key in ["by_source", "audio_check"]:
            table = d[key]
            for name in ["adaptive", "astra", "local", "fixed", "recalibrated_astra"]:
                stat = table[name]
                self.assertEqual(
                    stat["correct"] + stat["false_alerts"] + stat["misses"], table["n"]
                )
                if name != "adaptive":
                    paired = table["vs_" + name]
                    self.assertEqual(
                        paired["gains"] - paired["losses"],
                        table["adaptive"]["correct"] - stat["correct"],
                    )
        self.assertIn(
            d["freeze"], (ROOT / "docs/card-protocol.md").read_text(encoding="utf8")
        )
