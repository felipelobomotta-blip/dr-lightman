"""One manually selected first-round object description per guest, in EAF order."""
import hashlib
import random
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

# Inclusive nonempty Guest_verbal indices. No host guesses or reveals.
CLAIMS = (
    (7, 7),
    (3, 5),
    (1, 2),
    (3, 5),
    (4, 4),
    (3, 4),
    (4, 4),
    (4, 5),
    (5, 6),
    (5, 7),
    (4, 5),
    (13, 14),
    (3, 3),
    (0, 1),
    (4, 4),
    (3, 4),
    (2, 2),
    (1, 1),
    (0, 0),
    (8, 9),
    (2, 3),
    (1, 1),
    (5, 5),
    (3, 4),
    (3, 4),
)


def examples(path, labeled=False):
    if (
        hashlib.sha256(path.read_bytes()).hexdigest()
        != "50072c27a02cdaa962f254edd4bcbbe20318eb59b15010b67d8a028ecbef0bfe"
    ):
        raise ValueError("Unexpected Michigan archive")
    rows = []
    with zipfile.ZipFile(path) as z:
        for i, (start, end) in enumerate(CLAIMS, 1):
            root = ET.fromstring(
                z.read(f"multimodalDialog/annotations/{i}.BoL.An.Tr.eaf")
            )
            times = {
                x.get("TIME_SLOT_ID"): int(x.get("TIME_VALUE", -1))
                for x in root.iter("TIME_SLOT")
            }

            def tier(key):
                t = root.find(f"TIER[@TIER_ID='{key}']")
                return [
                    (
                        times[r.get("TIME_SLOT_REF1")],
                        times[r.get("TIME_SLOT_REF2")],
                        r[0].text,
                    )
                    for r in t.iter("ALIGNABLE_ANNOTATION")
                    if r[0].text
                ]

            spans = tier("Guest_verbal")[start : end + 1]
            phrase = " ".join(" ".join(v.split()) for a, b, v in spans)
            duration = sum(b - a for a, b, v in spans)
            row = dict(text=phrase, seconds=duration / 1000)
            if labeled:
                ms = [0, 0]
                for c, d, label in tier("Veracity_description"):
                    j = {"truthful": 0, "lie": 1}[label.strip().lower()]
                    ms[j] += sum(max(0, min(b, d) - max(a, c)) for a, b, v in spans)
                if ms[0] == ms[1] or sum(ms) > duration:
                    raise ValueError((i, ms, duration))
                row.update(y=int(ms[1] > ms[0]), pure=max(ms) == duration)
            rows.append(row)
    random.Random(63520).shuffle(rows)
    return rows


if __name__ == "__main__":
    for i, r in enumerate(examples(Path(sys.argv[1])), 1):
        print(i, round(r["seconds"], 3), r["text"])
