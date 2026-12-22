"""Paired transcription agreement with a fixed fallback and date blocks."""

from collections import defaultdict
import json
import math
from pathlib import Path
import random

ROOT = Path(__file__).resolve().parents[1]


def paired(rows):
    groups = defaultdict(list)
    wins = losses = 0
    for row in rows:
        a = row["astra"]
        local = row["local"]
        y = row["key"]
        if a not in ("A", "B") or y not in ("A", "B") or local not in (None, "A", "B"):
            raise ValueError("Invalid input")
        change = int((local or a) == y) - int(a == y)
        groups[row["day"]].append(change)
        wins += change > 0
        losses += change < 0
    n = wins + losses
    mcnemar = min(
        1.0, 2 * sum(math.comb(n, i) for i in range(min(wins, losses) + 1)) / 2**n
    )
    blocks = [(sum(g), len(g)) for g in groups.values()]
    # Exact sign-flip distribution under the paired day-level exchangeability null.
    counts = {0: 1}
    for d, _ in blocks:
        if not d:
            continue
        updated = defaultdict(int)
        for key, qty in counts.items():
            updated[key - d] += qty
            updated[key + d] += qty
        counts = updated
    p = sum(v for k, v in counts.items() if abs(k) >= abs(wins - losses)) / sum(
        counts.values()
    )
    rng = random.Random(241222)

    def draw():
        sample = rng.choices(blocks, k=len(blocks))
        return sum(row[0] for row in sample) / sum(row[1] for row in sample)

    boot = sorted(draw() for _ in range(20000))
    return dict(
        n=len(rows),
        dates=len(blocks),
        astra_correct=sum(r["astra"] == r["key"] for r in rows),
        resolved=sum(r["local"] is not None for r in rows),
        local_correct=sum(r["local"] == r["key"] for r in rows),
        assisted_correct=sum((r["local"] or r["astra"]) == r["key"] for r in rows),
        wins=wins,
        losses=losses,
        delta=(wins - losses) / len(rows),
        mcnemar=mcnemar,
        day_p=p,
        day_ci95=[boot[499], boot[19499]],
        supported=bool(wins > losses and boot[499] > 0 and mcnemar < 0.05 and p < 0.05),
    )


def evaluate(rows):
    if len(rows) != 180 or [r["id"] for r in rows] != list(range(1, 181)):
        raise ValueError("Incomplete panel")
    for k in ("sha256", "asset"):
        if len(set(r[k] for r in rows)) != 180:
            raise ValueError("Duplicate recording")
    clean = [r for r in rows if not r["flag"]]
    return dict(
        primary=paired(rows),
        flagged=len(rows) - len(clean),
        exploratory_unflagged=paired(clean) if clean else None,
        hours=sum(r["seconds"] for r in rows) / 3600,
    )


def timing(rows):
    selected = [r for r in rows if "alignment" in r]
    if not selected:
        raise ValueError("No timing diagnostic")

    def outcomes(name):
        return [row["alignment"][name] == row["key"] for row in selected]

    previous = outcomes("previous")
    retimed = outcomes("retimed")
    blind = outcomes("second_reader")
    return dict(
        n=len(selected),
        dates=len(set(r["day"] for r in selected)),
        first_reader_correct=sum(r["astra"] == r["key"] for r in selected),
        second_reader_correct=sum(blind),
        first_reader_flags=sum(r["flag"] for r in selected),
        second_reader_flags=sum(r["alignment"]["flag"] for r in selected),
        short_recovered=sum(previous),
        retimed_recovered=sum(retimed),
        gained=sum(not a and b for a, b in zip(previous, retimed)),
        lost=sum(a and not b for a, b in zip(previous, retimed)),
    )


if __name__ == "__main__":
    data = json.loads((ROOT / "validation/recording-readings.json").read_bytes())
    print(json.dumps(dict(comparison=evaluate(data), timing=timing(data)), indent=2))
