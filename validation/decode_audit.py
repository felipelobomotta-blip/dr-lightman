"""Score only changes involving the final turn of each official DECODE test dialogue."""
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from lightman.semantic import compare_meaning


def audit(path):
    if (
        hashlib.sha256(path.read_bytes()).hexdigest()
        != "084aab98652a04ce4a78c1a63d91575f5ab416a0c474b962ca1f4508a56b7484"
    ):
        raise ValueError("Expected the official v0.1 release")
    tp = fp = tn = fn = 0
    with ZipFile(path) as z, z.open("decode_v0.1/test.jsonl") as stream:
        for raw in stream:
            row = json.loads(raw)
            turns = [
                dict(
                    speaker_id=str(t["agent_id"]),
                    speaker="entrevistado",
                    text=t["text"],
                    start_ms=2 * i,
                    end_ms=2 * i + 1,
                )
                for i, t in enumerate(row["turns"])
            ]
            hit = any(p["end"] == turns[-1]["start_ms"] for p in compare_meaning(turns))
            label = row["is_contradiction"]
            if type(label) is not bool:
                raise ValueError("Invalid label")
            tp += hit and label
            fp += hit and not label
            tn += not hit and not label
            fn += not hit and label
    assert tp + fp + tn + fn == 4216
    return dict(
        dialogues=tp + fp + tn + fn,
        tp=tp,
        fp=fp,
        tn=tn,
        fn=fn,
        precision=tp / (tp + fp) if tp + fp else None,
        recall=tp / (tp + fn),
        false_positive_rate=fp / (fp + tn),
        accuracy=(tp + tn) / (tp + fp + tn + fn),
    )


if __name__ == "__main__":
    print(json.dumps(audit(Path(sys.argv[1])), indent=2))
