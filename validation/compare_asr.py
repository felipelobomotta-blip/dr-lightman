"""Paired comparison by recording. No audio or transcription needed."""

from pathlib import Path
import json
import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def compare():
    def load(name):
        rows = json.loads((ROOT / "reports" / name).read_text(encoding="utf8"))["rows"]
        result = {r["id"]: r for r in rows}
        if len(rows) != len(result):
            raise ValueError("Duplicate ID")
        return result

    a, b = load("v14-tiny-ptbr.json"), load("v15-small.json")
    if a.keys() != b.keys() or any(a[i]["ref"] != b[i]["ref"] for i in a):
        raise ValueError("Unpaired inputs")
    counts = np.array([[a[i]["ref"], a[i]["edits"], b[i]["edits"]] for i in sorted(a)])
    totals = counts.sum(axis=0)
    boot = counts[
        np.random.default_rng(42).integers(0, len(counts), (10000, len(counts)))
    ].sum(axis=1)
    gains = (boot[:, 1] - boot[:, 2]) * 100 / boot[:, 0]
    return dict(
        recordings=len(counts),
        totals=totals.tolist(),
        wer=(totals[1:] * 100 / totals[0]).round(2).tolist(),
        improvement_pp=round(float(100 * (totals[1] - totals[2]) / totals[0]), 2),
        paired_bootstrap_ci95_pp=np.percentile(gains, [2.5, 97.5]).round(2).tolist(),
        better=int((counts[:, 1] > counts[:, 2]).sum()),
        worse=int((counts[:, 1] < counts[:, 2]).sum()),
        ties=int((counts[:, 1] == counts[:, 2]).sum()),
    )


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
