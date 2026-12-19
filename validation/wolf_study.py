"""Fit the adaptive gate using development examples only. Lock before scoring."""
import argparse
import hashlib
import json
import re
import sys
import wave
from pathlib import Path

import cv2
import numpy as np
from paired import parse_scores
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from werewolf import digest, partitions, prompt, read, records, target

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from lightman.adaptive import AdaptiveFusion
from lightman.scope import acoustic


def linguistic(r):
    words = re.findall("[a-z']+", r["text"].lower())
    previous = [s.lower() for s in r["context"]]
    return {
        "claimed": r["role"],
        "elapsed": min(3, r["t"] / 120),
        "words": min(len(words), 25) / 10,
        "short": float(len(words) <= 5),
        "other_mention": float(
            any(r["role"] in s and s.startswith("other:") for s in previous)
        ),
        "prior_speech": sum(s.startswith("target:") for s in previous) / 3,
        "denial": float(any(x in words for x in ("no", "not", "didn't", "never"))),
        "detail": float(
            any(
                x in words
                for x in (
                    "saw",
                    "looked",
                    "switched",
                    "stole",
                    "took",
                    "swapped",
                    "checked",
                    "woke",
                    "picked",
                )
            )
        ),
        "reason": float("because" in words),
        "emphasis": float("actually" in words or "really" in words),
    }


def measurements(path):
    with wave.open(str(path.with_suffix(".wav"))) as f:
        if (f.getframerate(), f.getnchannels(), f.getsampwidth(), f.getnframes()) != (
            16000,
            1,
            2,
            96000,
        ):
            raise ValueError("Bad audio window")
        a = np.frombuffer(f.readframes(96000), dtype="<i2") / 32768
    sound, _ = acoustic(a)
    db = np.array([z[1] for z in sound])
    voiced = np.array([z[0] is not None for z in sound])
    frames = cv2.imread(str(path.with_suffix(".jpg")), 0)
    if frames is None or frames.shape != (496, 560):
        raise ValueError("Bad frame sheet")
    frames = frames.reshape(4, 124, 560).astype(float)
    motion = np.mean(np.abs(np.diff(frames, axis=0)))
    quality = 0.5 * min(1, voiced.mean() * 3) + 0.5 * min(1, frames.std() / 40)
    # Group microphone and whole-frame changes. No personal attributes.
    return (
        np.array(
            [voiced.mean(), np.std(db) / 12, np.mean(db < -40), min(2, motion / 12)]
        ),
        quality,
    )


def signals(root, key, rows):
    x, q = [], []
    for k, r in enumerate(rows, 1):
        path = root / key / f"{k:03d}"
        if path.with_suffix(".txt").read_text(encoding="utf8") != prompt(r):
            raise ValueError("Packet order mismatch")
        features, quality = measurements(path)
        x.append(features)
        q.append(quality)
    return np.array(x), q


def local(train, y, cy, cx, query, qx):
    model = make_pipeline(DictVectorizer(), LogisticRegression(C=0.65, max_iter=1000))
    model.fit([linguistic(r) for r in train], y)
    text = model.predict_proba([linguistic(r) for r in query])[:, 1]
    av = LogisticRegression(C=0.35, max_iter=1000).fit(cx, cy).predict_proba(qx)[:, 1]
    return 0.8 * text + 0.2 * av


def subset(rows, index):
    return [rows[i] for i in index]


def crossfit(train, y, cal, cy, cx):
    estimates = np.full(len(cal), np.nan)
    for source in sorted(set(r["source"] for r in cal)):
        ix = np.array([r["source"] != source for r in train])
        ci = np.array([r["source"] != source for r in cal])
        estimates[~ci] = local(
            subset(train, np.where(ix)[0]),
            y[ix],
            cy[ci],
            cx[ci],
            subset(cal, np.where(~ci)[0]),
            cx[~ci],
        )
    if not np.isfinite(estimates).all():
        raise ValueError("Missing cross-fit predictions")
    return estimates


def scores(root, key, n):
    return parse_scores(
        json.loads((root / (key + ".json")).read_text(encoding="utf-8-sig")), n
    )


def prepare(root):
    games = read(root)
    ids, cids, hids = partitions(games)
    train, cal, hold = [records(games, idx) for idx in (ids, cids, hids)]
    if (len(train), len(cal), len(hold)) != (205, 71, 63):
        raise ValueError("Different population")
    y, cy = [
        np.array([target(games[r["game"]], r) for r in split]) for split in (train, cal)
    ]
    cx, cq = signals(root, "C", cal)
    hx, hq = signals(root, "H", hold)
    cmodel = crossfit(train, y, cal, cy, cx)
    local_scores = local(train, y, cy, cx, hold, hx)
    ca = scores(root, "C", len(cal))
    gate = AdaptiveFusion.fit(cmodel, ca, cq, cy)
    scaled = LogisticRegression(C=1, max_iter=1000).fit((ca[:, None] - 0.5) * 4, cy)
    print(
        "Development only",
        [
            (name, int(((p >= 0.5) == cy).sum()), round(float(roc_auc_score(cy, p)), 3))
            for name, p in [("Astra", ca), ("local", cmodel)]
        ],
    )
    return dict(
        coefficients=gate.coefficients,
        platt=[float(scaled.intercept_[0]), float(scaled.coef_[0, 0])],
        local=local_scores.tolist(),
        quality=hq,
        packets=[digest(root / k) for k in ("C", "H")],
    )


def fingerprint(root):
    paths = [
        Path(__file__),
        ROOT / "src/lightman/adaptive.py",
        ROOT / "src/lightman/scope.py",
        ROOT / "validation/werewolf.py",
        ROOT / "validation/paired.py",
        *(root / f"{s}.json" for s in ["train", "val", "test", "C"]),
    ]
    return hashlib.sha256(
        b"".join(
            hashlib.sha256(f.read_bytes().replace(b"\r\n", b"\n")).digest()
            for f in paths
        )
    ).hexdigest()


def lock(root):
    path = root / "frozen.json"
    if (root / "H.json").exists() or path.exists():
        raise ValueError("Already frozen or scores present")
    obj = prepare(root)
    obj["code_and_inputs"] = fingerprint(root)
    with path.open("x", encoding="utf8") as f:
        json.dump(obj, f, sort_keys=True)
    print("Model and input digest", hashlib.sha256(path.read_bytes()).hexdigest())


def paired_metrics(y, groups, methods):
    if set(y) != {0, 1} or len(groups) != len(y):
        raise ValueError("Both classes and a group per row required")
    result = {"n": len(y), "mismatches": int(y.sum()), "groups": len(set(groups))}
    rng = np.random.default_rng(191226)
    ids = np.unique(groups)
    draws = rng.integers(len(ids), size=(10000, len(ids)))

    def interval(v):
        return np.percentile(v, [2.5, 97.5]).round(2).tolist()

    hits = {}
    sampled = {}
    for name, p in methods.items():
        if (
            len(p) != len(y)
            or not np.isfinite(p).all()
            or np.min(p) < 0
            or np.max(p) > 1
        ):
            raise ValueError("Invalid predictions")
        correct = (p >= 0.5) == y
        hits[name] = correct
        counts = np.array(
            [[correct[groups == g].sum(), (groups == g).sum()] for g in ids]
        )
        boot = counts[draws].sum(1)
        sampled[name] = 100 * boot[:, 0] / boot[:, 1]
        result[name] = dict(
            correct=int(correct.sum()),
            accuracy=round(float(100 * correct.mean()), 2),
            balanced=round(
                float(50 * (correct[y == 0].mean() + correct[y == 1].mean())), 2
            ),
            auc=round(float(roc_auc_score(y, p)), 4),
            brier=round(float(np.mean((p - y) ** 2)), 4),
            false_alerts=int((~correct[y == 0]).sum()),
            misses=int((~correct[y == 1]).sum()),
            accuracy_interval=interval(sampled[name]),
        )
    for name in methods:
        if name == "adaptive":
            continue
        delta = hits["adaptive"].astype(int) - hits[name]
        result["vs_" + name] = dict(
            gains=int(sum(delta > 0)),
            losses=int(sum(delta < 0)),
            difference_pp=round(float(100 * delta.mean()), 2),
            interval=interval(sampled["adaptive"] - sampled[name]),
        )
    return result


def evaluate(root, expected):
    raw = (root / "frozen.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Wrong freeze")
    obj = json.loads(raw)
    if obj["code_and_inputs"] != fingerprint(root) or obj["packets"] != [
        digest(root / k) for k in ("C", "H")
    ]:
        raise ValueError("Changed packets, scorer or reference data")
    lm = np.asarray(obj["local"])
    a = scores(root, "H", len(lm))
    gate = AdaptiveFusion(tuple(obj["coefficients"]))
    combined, weights = np.array(
        [gate.combine(*args) for args in zip(lm, a, obj["quality"])]
    ).T
    intercept, slope = obj["platt"]
    methods = {
        "astra": a,
        "local": lm,
        "fixed": 0.72 * lm + 0.28 * a,
        "recalibrated_astra": 1 / (1 + np.exp(-intercept - slope * (a - 0.5) * 4)),
        "adaptive": combined,
    }
    games = read(root)
    _, _, test = partitions(games)
    rows = records(games, test)
    y = np.asarray([target(games[r["game"]], r) for r in rows])
    sources = np.asarray([r["source"] for r in rows])
    speakers = np.asarray([games[r["game"]]["playerNames"][r["seat"]] for r in rows])
    report = dict(
        freeze=expected,
        astra_digest=hashlib.sha256((root / "H.json").read_bytes()).hexdigest(),
        games=len(test),
        speakers=len(set(speakers)),
        gate=obj["coefficients"],
        astra_weight_percentiles=np.percentile(weights, [0, 25, 50, 75, 100])
        .round(4)
        .tolist(),
        by_source=paired_metrics(y, sources, methods),
        speaker_sensitivity=paired_metrics(y, speakers, methods)["vs_astra"],
    )
    flags = json.loads((root / "audio_flags.json").read_text())
    if len(set(flags)) != len(flags) or any(
        type(i) != int or i < 1 or i > len(y) for i in flags
    ):
        raise ValueError("Invalid review flags")
    ok = ~np.isin(np.arange(1, len(y) + 1), flags)
    report["audio_check"] = paired_metrics(
        y[ok], sources[ok], {k: v[ok] for k, v in methods.items()}
    )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument(
        "--score", help="SHA256 of frozen.json recorded before unblinding"
    )
    args = parser.parse_args()
    if args.score:
        result = evaluate(args.root, args.score)
        (args.root / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    else:
        lock(args.root)
