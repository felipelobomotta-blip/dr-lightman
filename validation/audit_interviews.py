"""Reconstruct the frozen inputs from public IDs and check both panels offline."""

import csv
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sys

from interview_panel import HASHES, topic, digest

ROOT = Path(__file__).resolve().parents[1]
KEYS = {
    "panel": "9b7f93aff037303996bea5033c58dbd6aba73f95078a8afe27a33dc1947a95ae",
    "replication": "bd65e1b76d747e4d150e8f145609810310e603c582bdbf98114e35b2b6b3a8bf",
}
TRAIN = "1d61a85be60d0f607f7d9bd8d59e447c3e91d3bac02fb91b715f5d9ff726e6d3"


def audit(folder):
    data = {}
    for split, expected in dict(HASHES, train=TRAIN).items():
        path = folder / (split + ".csv")
        if digest(path) != expected:
            raise ValueError("Unexpected " + split + " file")
        with path.open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                data[split, row["id"]] = row
    seen = {k: set() for k in ("id", "date", "speaker", "claim")}
    for name, expected in KEYS.items():
        rows = json.loads((ROOT / f"validation/{name}-readings.json").read_bytes())
        key = []
        for r in rows:
            item = data[r["split"], r["id"]]
            if item["label"] != ("1" if r["incorrect"] else "5"):
                raise ValueError("Rating mismatch")
            claim = " ".join(item["statement"].split())
            record = dict(
                split=r["split"],
                id=r["id"],
                speaker=item["speaker"].strip().lower(),
                date=datetime.strptime(item["date"], "%B %d, %Y").date().isoformat(),
                context=item["context"].strip(),
                claim=claim,
                query=topic(claim),
                incorrect=r["incorrect"],
            )
            for k, values in seen.items():
                if record[k] in values:
                    raise ValueError(f"Repeated {k}")
                values.add(record[k])
            key.append(record)
        raw = json.dumps(key, ensure_ascii=False, indent=1).encode()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("Frozen input mismatch")
        print(name, len(rows), "verified")
    print("Unique values", {k: len(values) for k, values in seen.items()})


if __name__ == "__main__":
    audit(Path(sys.argv[1]))
