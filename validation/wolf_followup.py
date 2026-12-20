"""Secondary study on previously unscored source videos with recurring players."""
import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from werewolf import clip, digest, partitions, picks, read, records, target
from wolf_study import ROOT, fingerprint, local, paired_metrics, scores, signals

from lightman.adaptive import AdaptiveFusion
from lightman.guarded import guarded

FIRST = "f0a673ccf157df89f5abbbe69a8578a3b9f1f6fca1a8bf00cb2c5c48ced4b9ca"


def extra_records(games):
    dev, cal, test = partitions(games)
    extra = [i for i, g in enumerate(games) if i not in dev + test and list(picks(g))]
    used = {games[i]["video_name"] for i in dev + test}
    if any(games[i]["video_name"] in used for i in extra):
        raise ValueError("Source overlap")
    rows = records(games, extra)
    if len(rows) != 44:
        raise ValueError("Cohort mismatch")
    return rows


def render(root):
    rows = extra_records(read(root))
    dst = root / "E"
    dst.mkdir(exist_ok=True)
    for n, r in enumerate(rows, 1):
        path = root / ("g%d.mp4" % r["game"])
        name = dst / f"{n:03d}"
        clip(path, name, r)
        # The wide-angle source places the middle players lower in the shot.
        if "Retro 2" not in r["source"]:
            continue
        cap = cv2.VideoCapture(str(path))
        frames = []
        try:
            for dt in [0, 0.65, 1.30, 1.95]:
                cap.set(cv2.CAP_PROP_POS_MSEC, (r["t"] + dt) * 1000)
                ok, im = cap.read()
                if not ok:
                    raise ValueError("Missing frame")
                h = len(im)
                frames.append(
                    cv2.resize(
                        im[int(0.245 * h) : int(0.635 * h)],
                        (560, 124),
                        interpolation=cv2.INTER_AREA,
                    )
                )
        finally:
            cap.release()
        if not cv2.imwrite(str(name.with_suffix(".jpg")), np.vstack(frames)):
            raise OSError("Save failed")


def check(root):
    h = hashlib.sha256()
    for path in (Path(__file__), ROOT / "src/lightman/guarded.py"):
        h.update(path.read_bytes().replace(b"\r\n", b"\n"))
    h.update(digest(root / "E").encode())
    h.update(fingerprint(root).encode())
    return h.hexdigest()


def freeze(root):
    if (root / "E.json").exists():
        raise ValueError("Exploratory scores already present")
    raw = (root / "frozen.json").read_bytes()
    first = json.loads(raw)
    if (
        hashlib.sha256(raw).hexdigest() != FIRST
        or first["code_and_inputs"] != fingerprint(root)
        or digest(root / "C") != first["packets"][0]
    ):
        raise ValueError("Primary study changed")
    games = read(root)
    dev, cal, _ = partitions(games)
    rows = extra_records(games)
    train, c = [records(games, idx) for idx in [dev, cal]]
    y, cy = [
        np.array([target(games[r["game"]], r) for r in group]) for group in [train, c]
    ]
    cx, _ = signals(root, "C", c)
    ex, q = signals(root, "E", rows)
    lm = local(train, y, cy, cx, rows, ex)
    obj = dict(
        check=check(root), local=lm.tolist(), quality=q, gate=first["coefficients"]
    )
    path = root / "followup.json"
    with path.open("x", encoding="utf8") as fp:
        json.dump(obj, fp, sort_keys=True)
    print(hashlib.sha256(path.read_bytes()).hexdigest())


def score(root, expected):
    raw = (root / "followup.json").read_bytes()
    obj = json.loads(raw)
    if hashlib.sha256(raw).hexdigest() != expected or obj["check"] != check(root):
        raise ValueError("Changed follow-up")
    gate = AdaptiveFusion(tuple(obj["gate"]))
    lm = np.array(obj["local"])
    a = scores(root, "E", 44)
    primary = np.array([gate.combine(*r)[0] for r in zip(lm, a, obj["quality"])])
    bounded, share = np.asarray(
        [guarded(gate, *r) for r in zip(lm, a, obj["quality"])]
    ).T
    games = read(root)
    rows = extra_records(games)
    y = np.array([target(games[r["game"]], r) for r in rows])
    data = paired_metrics(
        y,
        np.array([r["source"] for r in rows]),
        dict(
            astra=a,
            local=lm,
            original_gate=primary,
            fixed=0.72 * lm + 0.28 * a,
            adaptive=bounded,
        ),
    )
    return dict(
        freeze=expected,
        local_weight_range=[float(share.min()), float(share.max())],
        astra_digest=hashlib.sha256((root / "E.json").read_bytes()).hexdigest(),
        by_source=data,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--score")
    parser.add_argument("--render", action="store_true")
    args = parser.parse_args()
    if args.render:
        render(args.root)
    elif args.score:
        (args.root / "followup-result.json").write_text(
            json.dumps(score(args.root, args.score), indent=2) + "\n"
        )
    else:
        freeze(args.root)
