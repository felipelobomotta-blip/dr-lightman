import json
from pathlib import Path
import unittest

from validation.paired import evaluate, parse_scores

ROOT = Path(__file__).resolve().parents[1]


class BlindStudyTests(unittest.TestCase):
    def test_bad_predictions_fail_closed(self):
        for values in [
            [12],
            [10, None],
            [True, 23],
            [1, 101],
            [float("nan"), 1],
            [-1, 4],
        ]:
            with self.assertRaises(ValueError):
                parse_scores(values, 2)
        for score in [float("inf"), -1, 1.1, float("nan")]:
            with self.assertRaises(ValueError):
                evaluate([1, 0], [1, 2], [0.3, score], [0.1, 0.2])

    def test_missing_or_misaligned_rows(self):
        for y in [[1, 1], [0, 1, 1], [1, 2]]:
            with self.assertRaises(ValueError):
                evaluate(y, [1, 2], [0.1, 0.4], [0.3, 0.2])

    def test_fixed_weights_and_ties(self):
        r = evaluate(
            [1, 0, 0, 1], [1, 1, 2, 2], [0.5, 0.5, 0.32, 0.69], [0.5, 0.5, 1, 0]
        )
        self.assertEqual(r["lightman"]["correct"], 3)
        self.assertEqual(r["fusion"]["correct"], 1)
        self.assertEqual(r["paired"]["fusion_vs_lightman"]["lost"], 2)
        self.assertEqual(r["astra"]["fp"], 2)
        self.assertEqual(r["lightman"]["auc"], 0.875)

    def test_paired_resampling_preserves_groups(self):
        r = evaluate(
            [1, 0, 1, 0], [3, 3, 5, 5], [0.7, 0.7, 0.2, 0.2], [0.7, 0.7, 0.2, 0.2]
        )
        self.assertEqual(r["lightman"]["accuracy_ci95"], [50, 50])
        self.assertEqual(r["paired"]["fusion_vs_astra"]["delta_pp_ci95"], [0, 0])

    def test_public_aggregates_reconcile(self):
        d = json.loads((ROOT / "reports/astra-v18.json").read_text())
        for name in ("trials", "box", "box_unmixed", "mixed_cases"):
            table = d[name]
            for arm in ("lightman", "astra", "fusion"):
                r = table[arm]
                self.assertEqual(r["correct"] + r["fp"] + r["fn"], table["n"])
                self.assertAlmostEqual(
                    100 * r["correct"] / table["n"], r["accuracy"], delta=0.0051
                )
            for key, pair in table["paired"].items():
                a, b = key.split("_vs_")
                self.assertEqual(
                    table[a]["correct"] - table[b]["correct"],
                    pair["gained"] - pair["lost"],
                )
        old = json.loads((ROOT / "reports/courtroom-v17.json").read_text())
        for key in ("correct", "fp", "fn", "balanced", "auc"):
            self.assertEqual(
                old["seed42"]["lightman"][key], d["trials"]["lightman"][key]
            )
        self.assertEqual(
            d["case_role_auc"]["lightman"],
            old["within_case_and_role"]["mean_within_group_auc"]["lightman"],
        )
