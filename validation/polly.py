"""Matched pairs. Fit and lock on development speakers before reading test scores."""
import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
from polly_packets import eligible
from sklearn.linear_model import LogisticRegression

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from lightman.personal import fuse_pair


def text_features(text):
    words = re.findall(r"\b[\w']+\b", text.lower())
    n = max(len(words), 12)
    rate = lambda vocab: min(3.0, 25 * sum(w in vocab.split() for w in words) / n)
    return np.array(
        [
            min(3.0, 25 * sum(w[0].isdigit() for w in words) / n),
            rate(
                "percent percentage million billion trillion hundred thousand half double twice more less most highest lowest best worst largest smallest ever first last"
            ),
            rate(
                "one two three four five six seven eight nine ten twenty thirty forty fifty sixty seventy eighty ninety"
            ),
            rate(
                "was were did had has have been made since years year before after already ago"
            ),
            rate(
                "will shall should want hope need must going future would could believe"
            ),
            rate("not never no nobody nothing none always only every all everyone"),
        ]
    )


def profile(x, channel):
    a = np.asarray(x[channel])
    if len(a) < 2:
        return None
    if channel == "face":
        return np.median(a, axis=0) / [5, 8]
    return np.r_[
        np.median(a[:, :2], axis=0) / [3, 3],
        np.median(abs(a), axis=0) / [3, 3, 0.25, 0.25],
    ]


def design(root, folder, ids):
    features = json.loads((root / (folder + ".features")).read_bytes())
    rows = []
    for i in ids:
        clips = []
        for side in "AB":
            key = f"{i:03d}{side}"
            files = [
                (root / folder / (key + ext)).read_bytes()
                for ext in (".jpg", ".wav", ".txt")
            ]
            row = features[key]
            if hashlib.sha256(b"".join(files)).hexdigest() != row["digest"]:
                raise ValueError("Media changed")
            clips.append((text_features(files[2].decode("utf8")), row))
        (a, x), (b, y) = clips
        channels = [b - a]
        valid = []
        for k, size in [("audio", 6), ("face", 2)]:
            left, right = profile(x, k), profile(y, k)
            valid.append(left is not None and right is not None)
            channels.append(right - left if valid[-1] else np.zeros(size))
        rows.append((np.clip(np.concatenate(channels), -2.5, 2.5), valid))
    return np.stack([r[0] for r in rows]), np.array([r[1] for r in rows])


def model(train, y):
    # No intercept. Exchanging A and B negates the log odds.
    return LogisticRegression(C=0.12, fit_intercept=False, max_iter=1000).fit(train, y)


def crossfit(x, y):
    scores = []
    for i in range(len(x)):
        train = np.arange(len(x)) != i
        scores.append(model(x[train], y[train]).predict_proba(x[i : i + 1])[0, 1])
    return np.array(scores)


def reader(path, count):
    p = json.loads(path.read_text("utf-8-sig"))
    if (
        not isinstance(p, list)
        or len(p) != count
        or any(type(x) != int or not 0 <= x <= 100 for x in p)
    ):
        raise ValueError("Require one probability in integer percent per pair")
    return np.array(p) / 100


def fingerprint(root):
    files = [
        Path(__file__),
        ROOT / "src/lightman/personal.py",
        ROOT / "validation/polly_packets.py",
        ROOT / "validation/polly_features.py",
        ROOT / "src/lightman/scope.py",
        root / "catalog.csv",
        root / "reader-dev.json",
        root / "development.features",
        root / "evaluation.features",
    ]
    return hashlib.sha256(
        b"".join(
            hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).digest()
            for p in files
        )
    ).hexdigest()


def predicted(pairs):
    return np.array([int(pair[1]["label"] == "F") for pair in pairs])


def blend(scores, local, w):
    return np.array([fuse_pair(a, l, w) for a, l in zip(scores, local)])


def freeze(root):
    if (root / "reader-test.json").exists():
        raise ValueError("Already evaluated")
    pairs = eligible((root / "catalog.csv").read_bytes())
    y = predicted(pairs[:20])
    x, valid = design(root, "development", range(1, 21))
    z, test_valid = design(root, "evaluation", range(21, 69))
    use = np.repeat([True, *(valid.sum(axis=0) >= 8)], [6, 6, 2])
    if not use[6]:
        raise ValueError("Insufficient coverage for personalization")
    dev = reader(root / "reader-dev.json", 20)
    local = crossfit(x[:, use], y)
    losses = [
        (float(np.mean((blend(dev, local, w) - y) ** 2)), w) for w in (0.20, 0.35, 0.50)
    ]
    w = min(losses)[1]
    results = dict(
        code=fingerprint(root),
        weight=w,
        brier=losses,
        usable_pairs=[valid.sum(axis=0).tolist(), test_valid.sum(axis=0).tolist()],
        active=use.tolist(),
        coefficients=model(x[:, use], y).coef_[0].tolist(),
        local=model(x[:, use], y).predict_proba(z[:, use])[:, 1].tolist(),
        language=model(x[:, :6], y).predict_proba(z[:, :6])[:, 1].tolist(),
    )
    path = root / "pair-lock.json"
    with path.open("x", encoding="utf8") as f:
        json.dump(results, f, sort_keys=True)
    print(
        "Development",
        losses,
        results["usable_pairs"],
        sum((local >= 0.5) == y),
        sum((dev >= 0.5) == y),
    )
    print(hashlib.sha256(path.read_bytes()).hexdigest())


def exact(g, l):
    n = g + l
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(min(g, l) + 1)) / 2**n)


def compare(y, probs):
    if len(y) == 0:
        raise ValueError("No pairs")
    samples = np.random.default_rng(20261220).integers(len(y), size=(20000, len(y)))
    hit = {}
    out = {"pairs": len(y)}

    def interval(v):
        return (
            np.percentile(100 * v[samples].mean(axis=1), [2.5, 97.5]).round(2).tolist()
        )

    for k, p in probs.items():
        if (
            len(p) != len(y)
            or not np.isfinite(p).all()
            or np.min(p) < 0
            or np.max(p) > 1
        ):
            raise ValueError("Invalid probabilities")
        hit[k] = ((p >= 0.5) == y).astype(int)
        out[k] = dict(
            correct=int(hit[k].sum()),
            accuracy=round(float(100 * hit[k].mean()), 2),
            ci95=interval(hit[k]),
            brier=round(float(np.mean((p - y) ** 2)), 5),
        )
    for k, v in hit.items():
        if k == "fusion":
            continue
        diff = hit["fusion"] - v
        g, l = int(sum(diff > 0)), int(sum(diff < 0))
        out["vs_" + k] = dict(
            gained=g,
            lost=l,
            delta=round(float(100 * diff.mean()), 2),
            ci95=interval(diff),
            mcnemar_two_sided=round(exact(g, l), 6),
        )
    return out


def score(root, digest):
    raw = (root / "pair-lock.json").read_bytes()
    locked = json.loads(raw)
    if hashlib.sha256(raw).hexdigest() != digest or locked["code"] != fingerprint(root):
        raise ValueError("Wrong lock or inputs")
    design(root, "development", range(1, 21))
    _, valid = design(root, "evaluation", range(21, 69))
    a = reader(root / "reader-test.json", 48)
    l, t = map(np.asarray, (locked["local"], locked["language"]))
    methods = dict(
        astra=a,
        local=l,
        language=t,
        without_voice=blend(a, t, locked["weight"]),
        fusion=blend(a, l, locked["weight"]),
    )
    pairs = eligible((root / "catalog.csv").read_bytes())[20:]
    y = predicted(pairs)
    flags = json.loads((root / "review-flags.json").read_text())
    if (
        not isinstance(flags, list)
        or len(flags) != len(set(flags))
        or any(type(i) != int or i not in range(21, 69) for i in flags)
    ):
        raise ValueError("Invalid flags")
    clean = ~np.isin(np.arange(21, 69), flags)
    same = np.array([p[0]["video_url"] == p[1]["video_url"] for p in pairs])
    out = dict(
        commitment=digest,
        weight=locked["weight"],
        paired_coverage=locked["usable_pairs"],
        face_enabled=locked["active"][-1],
        scores_hash=hashlib.sha256(
            (root / "reader-test.json").read_bytes()
        ).hexdigest(),
        primary=compare(y, methods),
    )
    for k, m in [
        ("usable_voice", valid[:, 0]),
        ("same_source", same),
        ("unflagged", clean),
    ]:
        out[k] = compare(y[m], {name: p[m] for name, p in methods.items()})
    (root / "aggregate.json").write_text(
        json.dumps(out, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("--score")
    args = p.parse_args()
    if args.score:
        score(args.root, args.score)
    else:
        freeze(args.root)
