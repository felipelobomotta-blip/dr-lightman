"""Build blinded packets from held-out LIAR2 interviews. No rationale or label in input."""
import csv
from datetime import datetime
import hashlib
import json
from pathlib import Path
import random
import re
import sys

HASHES = {
    "test": "93f31acb6795221f36d8e8050e9926b119b88464cad6f287e2269e77b33b1322",
    "valid": "b95d92b004f57e5771f60c9dca911d711c10de75f31085f72aac094ed9697a9b",
}
EXCLUDE = re.compile(
    r"elect|vot|ballot|polling|recount|primary|census|campaign|absentee|politifact|truth-o-meter|fact.check",
    re.I,
)
STOP = set(
    "what where when been will have been from that this more reported about time their into there some those said they than state just were never does people which only would with says year last years states there there after every country over under".split()
)


def topic(s):
    words = list(
        dict.fromkeys(
            w.strip("'")
            for w in re.findall(r"[A-Za-z]{4,}", s)
            if w.lower() not in STOP
        )
    )
    words.sort(key=lambda t: (not t[0].isupper(), -len(t)))
    return " ".join(words[:4])[:120].strip()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(folder, excluded, *, replication=False, previous=()):
    seen = set()
    items = []
    files = (
        {"train": "1d61a85be60d0f607f7d9bd8d59e447c3e91d3bac02fb91b715f5d9ff726e6d3"}
        if replication
        else HASHES
    )
    for r in previous:
        seen.update(r[k] for k in ("speaker", "date", "id", "claim"))
    for split, expected in files.items():
        path = folder / (split + ".csv")
        if digest(path) != expected:
            raise ValueError("Unexpected CSV")
        with path.open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                context = row["context"].strip()
                speaker = row["speaker"].strip().lower()
                claim = " ".join(row["statement"].split())
                if not re.search(r"\binterview\b", context, re.I) or re.search(
                    r"email|e-mail|written|interviews|transcript of|interviewed|social media",
                    context,
                    re.I,
                ):
                    continue
                if (
                    speaker in excluded
                    or len(speaker.split()) < 2
                    or row["label"] not in {"1", "5"}
                ):
                    continue
                if (
                    not 40 <= len(claim) <= 320
                    or EXCLUDE.search(claim + " " + row["subject"])
                    or len(topic(claim).split()) < 2
                ):
                    continue
                try:
                    stamp = (
                        datetime.strptime(row["date"], "%B %d, %Y").date().isoformat()
                    )
                except ValueError:
                    continue
                item = dict(
                    split=split,
                    id=row["id"],
                    speaker=speaker,
                    date=stamp,
                    context=context,
                    claim=claim,
                    query=topic(claim),
                    incorrect=row["label"] == "1",
                )
                items.append(item)
    rng = random.Random(231223 if replication else 231222)
    rng.shuffle(items)
    selected = []
    for label in [False, True]:
        for row in items:
            if row["incorrect"] != label or any(
                row[k] in seen for k in ("speaker", "date", "id", "claim")
            ):
                continue
            selected.append(row)
            seen.update(row[k] for k in ("speaker", "date", "id", "claim"))
            if sum(r["incorrect"] == label for r in selected) == 40:
                break
    rng.shuffle(selected)
    if len(selected) != 80:
        raise ValueError(f"Only {len(selected)} eligible rows")
    return selected


def build(folder, excluded, *, replication=False, previous=()):
    selected = rows(folder, excluded, replication=replication, previous=previous)
    blind = folder / "blind"
    blind.mkdir(exist_ok=True)
    for i in range(4):
        packets = [
            dict(n=n + 1, **{k: r[k] for k in ("speaker", "date", "context", "claim")})
            for n, r in enumerate(selected)
            if n // 20 == i
        ]
        (blind / f"raw{i}.json").write_bytes(
            json.dumps(packets, ensure_ascii=False, indent=1).encode()
        )
    (folder / "key.json").write_bytes(
        json.dumps(selected, ensure_ascii=False, indent=1).encode()
    )
    print(
        digest(folder / "key.json"), [digest(blind / f"raw{i}.json") for i in range(4)]
    )


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    build(folder, set(json.loads((folder / "exclude.json").read_bytes())))
