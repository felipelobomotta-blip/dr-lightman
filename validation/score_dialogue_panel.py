"""Paired analysis on 80 preselected interview statements."""

import json
import math
from pathlib import Path
import random

ROOT = Path(__file__).resolve().parents[1]


def local(evidence):
    signs = {k: set() for k in ("possible support", "possible conflict")}
    for host, signal in evidence:
        if signal in signs:
            signs[signal].add(host)
        elif signal != "review":
            raise ValueError("Bad signal")
    for label, other in [
        ("possible support", "possible conflict"),
        ("possible conflict", "possible support"),
    ]:
        if len(signs[label]) >= 2 and not signs[other]:
            return label == "possible conflict"
    return None


def scores(rows):
    if len(rows) != 80 or len(set(r["id"] for r in rows)) != 80:
        raise ValueError("Incomplete panel")
    y = [r["incorrect"] for r in rows]
    if not all(type(z) is bool for z in y) or sum(y) != 40:
        raise ValueError("Wrong reference labels")
    out = {
        "n": len(rows),
        "with_sources": sum(bool(r["sources"]) for r in rows),
        "passages": sum(len(r["sources"]) for r in rows),
    }
    decisions = {}
    for name in ("astra", "assisted", "local"):
        if name == "local":
            pred = [local(r["sources"]) for r in rows]
        else:
            if not all(type(r[name]) is int and 0 <= r[name] <= 100 for r in rows):
                raise ValueError("Invalid reading")
            pred = [r[name] >= 50 for r in rows]
        decisions[name] = pred
        out[name] = dict(
            correct=sum(a == b for a, b in zip(y, pred)),
            resolved=sum(p is not None for p in pred),
            false_alerts=sum(not a and b is True for a, b in zip(y, pred)),
            misses=sum(a and b is False for a, b in zip(y, pred)),
        )
        if name != "local":
            out[name]["brier"] = sum(
                (r[name] / 100 - t) ** 2 for r, t in zip(rows, y)
            ) / len(y)
    diff = [
        int(a == t) - int(b == t)
        for a, b, t in zip(decisions["assisted"], decisions["astra"], y)
    ]
    wins, losses = diff.count(1), diff.count(-1)
    n = wins + losses
    rng = random.Random(231222)
    boot = sorted(sum(rng.choices(diff, k=len(diff))) / len(diff) for _ in range(20000))
    out["paired"] = dict(
        wins=wins,
        losses=losses,
        delta=sum(diff) / len(y),
        ci95=[boot[499], boot[19499]],
        p=min(1, 2 * sum(math.comb(n, k) for k in range(min(wins, losses) + 1)) / 2**n),
    )
    return out


def replication(rows):
    fallback = [
        dict(r, assisted=r["assisted"] if r["sources"] else r["astra"]) for r in rows
    ]
    return {"raw": scores(rows), "fallback": scores(fallback)}


if __name__ == "__main__":
    for name, evaluate in [("panel", scores), ("replication", replication)]:
        readings = ROOT / f"validation/{name}-readings.json"
        print(json.dumps(evaluate(json.loads(readings.read_bytes())), indent=2))
