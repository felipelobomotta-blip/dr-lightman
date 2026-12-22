"""Rebuild the aggregate DECODE model on CPU. No text is stored in the weights."""
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from lightman import dialogue as d  # noqa: E402

SHA = "084aab98652a04ce4a78c1a63d91575f5ab416a0c474b962ca1f4508a56b7484"


def samples(z, split):
    with z.open("decode_v0.1/" + split + ".jsonl") as src:
        for i, line in enumerate(src):
            if i % 2500 == 0:
                print(split, i, flush=True, file=sys.stderr)
            row = json.loads(line)
            turns = [
                dict(
                    text=t["text"],
                    speaker="entrevistado",
                    speaker_id=str(t["agent_id"]),
                    start_ms=j * 2,
                    end_ms=j * 2 + 1,
                    tid=t["turn_id"],
                )
                for j, t in enumerate(row["turns"])
            ]
            last = turns[-1]
            old = [
                t
                for t in turns[:-1]
                if t["speaker_id"] == last["speaker_id"] and d.eligible(t)
            ]
            pairs = d.select(old, last) if d.eligible(last) else []
            labels = set(row.get("aggregated_contradiction_indices") or [])
            yield row["is_contradiction"], [
                (v, int(a["tid"] in labels and row["is_contradiction"]))
                for (a, b), v in zip(pairs, d.vectors(pairs), strict=True)
            ]


def fit(rows):
    X, y = zip(*(pair for _, pairs in rows for pair in pairs))
    X = np.asarray(X)
    X = np.column_stack((np.ones(len(y)), X))
    y = np.asarray(y)

    def loss(w):
        z = X @ w
        return (
            np.logaddexp(0, z).sum() - y @ z + 0.5 * (w[1:] @ w[1:]),
            X.T @ (expit(z) - y) + np.r_[0, w[1:]],
        )

    result = minimize(
        loss,
        np.zeros(X.shape[1]),
        jac=True,
        method="L-BFGS-B",
        options={"maxiter": 1500, "ftol": 1e-11},
    )
    if not result.success:
        raise RuntimeError(result.message)
    return dict(
        bias=float(result.x[0]),
        coefficients=result.x[1:].tolist(),
        training_pairs=len(y),
        positive_pairs=int(y.sum()),
    )


def scores(rows, model):
    return [
        (bool(label), max((d.value(x, model) for x, _ in pairs), default=-1e6))
        for label, pairs in rows
    ]


def threshold(dev, rate):
    negatives = sorted([s for label, s in dev if not label], reverse=True)
    return float(np.nextafter(negatives[int(rate * len(negatives))], np.inf))


def metrics(data, cut):
    tp = sum(y and s >= cut for y, s in data)
    fp = sum(not y and s >= cut for y, s in data)
    pos = sum(y for y, s in data)
    return dict(
        tp=tp,
        fp=fp,
        fn=pos - tp,
        tn=len(data) - pos - fp,
        precision=tp / (tp + fp) if tp + fp else None,
        recall=tp / pos,
        fpr=fp / (len(data) - pos),
    )


def main(path, folder):
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA:
        raise ValueError("Unexpected archive")
    with ZipFile(path) as z:
        model = fit(samples(z, "train"))
        dev = scores(samples(z, "dev"), model)
        model.update(strict=threshold(dev, 0.01), broad=threshold(dev, 0.05))
        (folder / "dialogue_weights.json").write_text(
            json.dumps(model, indent=2) + "\n"
        )
        report = {}
        for split in ("dev", "test", "human-bot"):
            data = dev if split == "dev" else scores(samples(z, split), model)
            report[split] = {
                key: metrics(data, model[key]) for key in ("strict", "broad")
            }
            print(split, report[split], flush=True, file=sys.stderr)
        (folder / "dialogue-v23.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
