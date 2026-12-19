"""Unit tests for Dr. Lightman's optional local VLM fusion & selective abstention module."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lightman.vlm_fusion import (
    AXIS_NAMES,
    DualViewHead,
    view_features,
    build_biometric_dossier,
    fuse_with_abstention,
    logodds_to_prob,
    prob_to_logodds,
)


class VlmFusionTests(unittest.TestCase):
    def test_logodds_roundtrip_and_clamping(self):
        for p in (0.05, 0.25, 0.5, 0.75, 0.95):
            self.assertAlmostEqual(logodds_to_prob(prob_to_logodds(p)), p, places=5)
        # Extreme probabilities must stay finite
        self.assertTrue(abs(prob_to_logodds(0.0)) < 20.0)
        self.assertTrue(abs(prob_to_logodds(1.0)) < 20.0)

    def test_build_biometric_dossier_contains_measured_fields(self):
        session = {
            "duration": 10000,
            "turns": [
                {"text": "I arrived at eight thirty"},
                {"text": "No one else was there"},
            ],
            "scope": {
                "medians": {"1": 142.5},
                "quiet": [[1200, 1650], [4200, 4600]],
                "events": [
                    {
                        "kind": "pitch",
                        "label": "Pitch increase",
                        "value": "+22%",
                        "at": 3400,
                    }
                ],
            },
            "pairs": [{"kind": "time"}],
        }
        dossier = build_biometric_dossier(session)
        self.assertIn("Duration: 10.0s", dossier)
        self.assertIn("Voice 1: 142.5 Hz", dossier)
        self.assertIn("Pitch increase (+22%) @3.4s", dossier)
        self.assertIn("LITERAL STATEMENT DIVERGENCES (same voice): 1", dossier)

    @staticmethod
    def view(p):
        return dict.fromkeys(AXIS_NAMES, p)

    head = DualViewHead((0.0,) * 8, (1.0,) * 8, (0.125,) * 8, 0.0)

    def test_incomplete_evidence_cannot_become_a_score(self):
        for options in (
            {},
            {"vlm_axes": self.view(1)},
            {"head": self.head, "vlm_axes": self.view(0.99)},
        ):
            r = fuse_with_abstention(0.98, **options)
            self.assertTrue(r["abstained"])
            self.assertIsNone(r["fused_index"])

    def test_reference_formula(self):
        r = fuse_with_abstention(
            0.78, self.view(0.8), guided=self.view(0.8), head=self.head
        )
        self.assertAlmostEqual(r["vlm_index"], 0.8)
        self.assertAlmostEqual(r["fused_index"], 0.72 * 0.78 + 0.28 * 0.8)
        self.assertFalse(r["abstained"])

    def test_views_have_fixed_order(self):
        head = DualViewHead((0.0,) * 8, (1.0,) * 8, (1.0,) + (0.0,) * 7, 0.0)
        self.assertAlmostEqual(head.score(self.view(0.1), self.view(0.99)), 0.1)
        self.assertAlmostEqual(head.score(self.view(0.99), self.view(0.1)), 0.99)

    def test_symmetric_disagreement(self):
        result = fuse_with_abstention(
            0.5, self.view(0.04), guided=self.view(0.96), head=self.head
        )
        self.assertTrue(result["abstained"])
        self.assertAlmostEqual(result["fused_index"], 0.5)

    def test_invalid_inputs(self):
        for bad in [float("nan"), float("inf"), -1, 2, True]:
            with self.assertRaises(ValueError):
                view_features(self.view(0.5), self.view(bad))
            with self.assertRaises(ValueError):
                fuse_with_abstention(bad)
        with self.assertRaises(ValueError):
            view_features({}, self.view(0.2))
        with self.assertRaises(ValueError):
            DualViewHead((0.0,) * 8, (0.0,) * 8, (0.0,) * 8, 0.0)
        with self.assertRaises(ValueError):
            fuse_with_abstention(0.5, abstain_margin=0.51)

    def test_aggregate_integrity(self):
        d = json.loads(
            (ROOT / "reports" / "courtroom-v17.json").read_text(encoding="utf8")
        )
        self.assertEqual(d["clips"], d["distinct_sha256"])
        self.assertEqual(d["groups"], 32)
        self.assertEqual(d["seed42"]["fusion"]["fp"], 19)
        self.assertEqual(d["seed42"]["fusion"]["fn"], 20)
        for arm in [d["seed42"], *d["splits"].values()]:
            for v in arm.values():
                self.assertEqual(v["tn"] + v["fp"], 59)
                self.assertEqual(v["fn"] + v["tp"], 61)
                self.assertEqual(v["tp"] + v["tn"], v["correct"])
        self.assertEqual(
            d["better_splits"],
            sum(
                v["fusion"]["balanced"] > v["lightman"]["balanced"]
                for v in d["splits"].values()
            ),
        )

    def test_explorer_uses_current_aggregate_counts(self):
        sys.path.insert(0, str(ROOT))
        from scripts.benchmark import build, PAGE

        self.assertEqual(PAGE.read_text(encoding="utf8"), build())

    def test_stricter_cutoff_reduces_alerts_at_a_cost(self):
        d = json.loads(
            (ROOT / "reports" / "courtroom-v17.json").read_text(encoding="utf8")
        )
        for fold in d["splits"].values():
            self.assertLess(fold["training_target_15pct"]["fp"], fold["fusion"]["fp"])
            self.assertGreaterEqual(
                fold["training_target_15pct"]["fn"], fold["fusion"]["fn"]
            )
        self.assertEqual(
            d["stack_wins"],
            sum(
                v["stack"]["balanced"] > v["fusion"]["balanced"]
                for v in d["splits"].values()
            ),
        )

    def test_coverage_is_monotonic(self):
        d = json.loads(
            (ROOT / "reports" / "courtroom-v17.json").read_text(encoding="utf8")
        )
        sizes = [r["n"] for r in d["margin_curve"]]
        self.assertEqual(sizes, sorted(sizes, reverse=True))
        self.assertEqual(sizes[0], 120)
        self.assertEqual(sizes[8], 40)
