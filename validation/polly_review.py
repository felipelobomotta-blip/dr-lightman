"""Supplementary checks after the frozen paired analysis. No model selection."""
import json
import sys
from pathlib import Path

import numpy as np
from polly import blend, compare, eligible, predicted, reader, score

LOCK = "95b4c3e8a5f30d5ea8f60a626ebf26d86ef80e3f211e5f57b905042fb94c9d65"


def audit(root, lock):
    score(root, lock)
    out = json.loads((root / "aggregate.json").read_bytes())
    freeze = json.loads((root / "pair-lock.json").read_bytes())
    p = eligible((root / "catalog.csv").read_bytes())[20:]
    truth = predicted(p)
    a = reader(root / "reader-test.json", 48)
    l = np.asarray(freeze["local"])
    t = np.asarray(freeze["language"])
    f = blend(a, l, out["weight"])
    control = blend(a, t, out["weight"])
    methods = dict(astra=a, fusion=f, without_voice=control, local=l, language=t)
    broad = json.loads((root / "all-flags.json").read_text())
    keep = ~np.isin(np.arange(21, 69), broad)
    out["extended_review"] = compare(
        truth[keep], {k: v[keep] for k, v in methods.items()}
    )
    samples = np.random.default_rng(20261220).integers(48, size=(20000, 48))
    for k, method in [("astra", a), ("without_voice", control)]:
        delta = (f - truth) ** 2 - (method - truth) ** 2
        out["brier_vs_" + k] = dict(
            difference=round(float(delta.mean()), 6),
            ci95=np.percentile(delta[samples].mean(axis=1), [2.5, 97.5])
            .round(6)
            .tolist(),
        )
    return out


if __name__ == "__main__":
    print(
        json.dumps(
            audit(Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else LOCK),
            indent=2,
        )
    )
