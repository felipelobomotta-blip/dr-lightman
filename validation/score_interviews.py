"""Paired pilot analysis from public proposition IDs and aggregate search signals."""
from itertools import product
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]


def decision(signals):
    votes = {
        label: {r["url"] for r in signals if r["signal"] == label}
        for label in ["possible support", "possible conflict"]
    }
    for label, other in [
        ("possible conflict", "possible support"),
        ("possible support", "possible conflict"),
    ]:
        if len(votes[label]) >= 2 and not votes[other]:
            return label == "possible conflict"
    return None


def contrast(rows, merge=False):
    groups = {}
    wins = losses = 0
    for row in rows:
        key = row["video"]
        if merge and key in ("youtube", "david"):
            key = "shared"
        z = row["incorrect"]
        diff = int((row["assisted"] >= 50) == z) - int((row["astra"] >= 50) == z)
        wins += diff == 1
        losses += diff == -1
        groups[key] = groups.get(key, 0) + diff
    observed = abs(sum(groups.values()))
    extreme = sum(
        abs(sum(s * d for s, d in zip(signs, groups.values()))) >= observed
        for signs in product([-1, 1], repeat=len(groups))
    )
    return {
        "wins": wins,
        "losses": losses,
        "clusters": len(groups),
        "two_sided_p": extreme / 2 ** len(groups),
    }


def summarize(rows):
    y = [x["incorrect"] for x in rows]

    def score(calls):
        return {
            "resolved": sum(c is not None for c in calls),
            "correct": sum(c == z for c, z in zip(calls, y, strict=True)),
            "false_alerts": sum(c is True and not z for c, z in zip(calls, y)),
            "misses": sum(c is False and z for c, z in zip(calls, y)),
        }

    return dict(
        n=len(y),
        incorrect=sum(y),
        constant_accurate=len(y) - sum(y),
        astra=score([r["astra"] >= 50 for r in rows]),
        assisted=score([r["assisted"] >= 50 for r in rows]),
        local=score([decision(r["signals"]) for r in rows]),
        paired=contrast(rows),
        shared_speaker=contrast(rows, True),
    )


def evaluate(rows):
    cases = json.loads((ROOT / "validation/interview-panel.json").read_bytes())["cases"]
    if [(r["id"], r["video"]) for r in rows] != [(c["id"], c["video"]) for c in cases]:
        raise ValueError("Unexpected panel")
    for row in rows:
        if type(row["incorrect"]) is not bool or any(
            type(row[k]) is not int or not 0 <= row[k] <= 100
            for k in ("astra", "assisted")
        ):
            raise ValueError("Invalid reading")
        if any(
            r["signal"] not in {"review", "possible support", "possible conflict"}
            for r in row["signals"]
        ):
            raise ValueError("Unknown signal")
    return {
        "all": summarize(rows),
        "without_press_conference": summarize(
            [r for r in rows if r["video"] != "white"]
        ),
    }


if __name__ == "__main__":
    print(
        json.dumps(
            evaluate(
                json.loads((ROOT / "validation/interview-readings.json").read_bytes())
            ),
            indent=2,
        )
    )
