"""Replay the frozen controlled test. No download, model or external service."""
import json
import math
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from lightman.evidence import verify  # noqa: E402
from lightman.interview_context import text_report  # noqa: E402


def scores(y, p):
    return dict(
        correct=sum(a == b for a, b in zip(y, p)),
        false_alerts=sum(b and not a for a, b in zip(y, p)),
        misses=sum(a and not b for a, b in zip(y, p)),
    )


def paired(y, system, baseline):
    d = [int(a == c) - int(b == c) for a, b, c in zip(system, baseline, y)]
    wins = d.count(1)
    losses = d.count(-1)
    n = wins + losses
    p = min(
        1.0, 2 * sum(math.comb(n, j) for j in range(min(wins, losses) + 1)) / 2**n
    )
    rng = random.Random(21063)
    boot = sorted(sum(rng.choices(d, k=len(y))) for _ in range(20000))
    return dict(
        wins=wins,
        losses=losses,
        p=p,
        delta=sum(d) / len(y),
        bootstrap95=[boot[i] / len(y) for i in [499, 19499]],
    )


def evaluate(rows):
    if len(rows) != 19 or sorted(r["mission"] for r in rows) != [
        i for i in range(115, 135) if i != 118
    ]:
        raise ValueError("Expected the complete mission panel")
    refs = [r["record"] for r in rows]
    y = [r["altered"] for r in rows]
    if not all(type(v) is bool for v in y) or sum(y) != 9:
        raise ValueError("Invalid targets")

    def reader(k):
        if any(type(r[k]) is not int or not 0 <= r[k] <= 100 for r in rows):
            raise ValueError("Invalid reading")
        return [r[k] >= 50 for r in rows]

    arms = {"astra": reader("astra"), "astra_with_table": reader("astra_with_table")}
    coverage = {}
    for mode, memory, sources in [
        ("memory_only", True, []),
        ("table_only", False, refs),
        ("combined", True, refs),
    ]:
        pred = []
        local = []
        for i, r in enumerate(rows):
            raw = "0|2|R:1|" + r["context"] + "\n3|5|R:1|" + r["target"]
            turns = text_report(raw)["transcripts"]
            facts = verify(turns, sources, memory=memory)
            status = next((e["status"] for e in facts if e["start_ms"] == 3000), None)
            if status in ("supported", "conflict"):
                call = status == "conflict"
                local.append(call == y[i])
            else:
                call = arms["astra"][i]
            pred.append(call)
        arms[mode] = pred
        coverage[mode] = dict(resolved=len(local), correct=sum(local))
    checks = {"changed": 0, "repeat": 0, "other_speaker": 0}
    for r in rows:
        raw = "0|2|R:1|" + r["context"] + "\n3|5|R:1|" + r["target"]
        h, m = map(int, r["target"].rstrip(".").split()[-1].split(":"))
        for test in checks:
            minutes = (60 * h + m + (test != "repeat")) % 1440
            role = "2" if test == "other_speaker" else "1"
            extra = f"\n6|8|R:{role}|STS-{r['mission']} departed at {minutes//60:02}:{minutes%60:02}."
            last = verify(text_report(raw + extra)["transcripts"], refs)[-1]
            old = last["changed_from"]
            if last["start_ms"] == 6000 and (
                old and old["start_ms"] == 3000 if test == "changed" else old is None
            ):
                checks[test] += 1
    return dict(
        n=len(rows),
        altered=sum(y),
        arms={k: scores(y, v) for k, v in arms.items()},
        local=coverage,
        diagnostics=checks,
        paired={
            k: paired(y, arms["combined"], arms[k])
            for k in ["astra", "astra_with_table"]
        },
    )


if __name__ == "__main__":
    rows = json.loads((ROOT / "validation" / "launch-readings.json").read_bytes())
    print(json.dumps(evaluate(rows), indent=2))
