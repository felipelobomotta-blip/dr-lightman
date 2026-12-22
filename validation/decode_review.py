"""Choose the most sensitive review threshold below 5% false alerts on DECODE dev.
A tie favors fewer false alerts, then the higher threshold. Never fit on test data.
"""
from pathlib import Path
import sys
import json
import hashlib
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from lightman import semantic


def measure(z, name, thresholds):
    counters = {v: [0, 0, 0, 0] for v in thresholds}
    with z.open("decode_v0.1/" + name + ".jsonl") as stream:
        for raw in stream:
            row = json.loads(raw)
            turns = [
                dict(
                    speaker_id=str(t["agent_id"]),
                    speaker="entrevistado",
                    text=t["text"],
                    start_ms=i * 2,
                    end_ms=i * 2 + 1,
                )
                for i, t in enumerate(row["turns"])
            ]
            cache = {}

            def predict(pairs):
                todo = [p for p in pairs if p not in cache]
                cache.update(zip(todo, semantic.infer(todo)))
                return [cache[p] for p in pairs]

            last = turns[-1]["start_ms"]
            for threshold in thresholds:
                semantic.REVIEW_THRESHOLD = threshold
                hit = any(
                    x["end"] == last
                    for x in semantic.compare_meaning(
                        turns, predict, expanded=bool(threshold)
                    )
                )
                index = (0 if row["is_contradiction"] else 2) + (0 if hit else 1)
                counters[threshold][index] += 1
    return {
        v: dict(
            tp=tp,
            fn=fn,
            fp=fp,
            tn=tn,
            precision=tp / (tp + fp) if tp + fp else None,
            recall=tp / (tp + fn),
            fpr=fp / (fp + tn),
        )
        for v, (tp, fn, fp, tn) in counters.items()
    }


def main(path):
    if (
        hashlib.sha256(path.read_bytes()).hexdigest()
        != "084aab98652a04ce4a78c1a63d91575f5ab416a0c474b962ca1f4508a56b7484"
    ):
        raise ValueError("Wrong archive")
    with ZipFile(path) as z:
        dev = measure(z, "dev", [0.5, 0.65, 0.75, 0.85, 0.9, 0.95, 0.99])
        choice = max(
            (v for v in dev if dev[v]["fpr"] <= 0.05),
            key=lambda v: (dev[v]["recall"], -dev[v]["fpr"], v),
        )
        print("Dev threshold", choice, flush=True, file=sys.stderr)
        results = dict(dev=dev, choice=choice)
        for name in ("human-bot", "test"):
            strict, expanded = measure(z, name, [0, choice]).values()
            results[name] = dict(strict=strict, expanded=expanded)
        return results


if __name__ == "__main__":
    print(json.dumps(main(Path(sys.argv[1])), indent=2))
