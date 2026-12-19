"""Rebuild blinded packets from Lai et al.'s Werewolf Among Us release."""
import argparse
import hashlib
import json
import random
import re
import subprocess
from pathlib import Path

import cv2
import numpy as np

REVISION = "4bca742d186b788aba9f252e967e97665b23f8d7"
core = {"Mitchell", "Justin", "Mike", "Paul", "James", "Caitlynn"}


def part(g):
    names = set(g["playerNames"])
    return "train" if names <= core else "test" if not names & core else "mixed"


def sec(s):
    v = 0
    for n in s.split(":"):
        v = 60 * v + int(n)
    return v


def picks(g):
    seen = set()
    for j, d in enumerate(g["Dialogue"]):
        t = d["utterance"].lower().strip().replace("’", "'")
        m = re.search(
            r"\bi (?:was|started (?:off )?(?:as|with)|woke up as|originally was|started) (?:originally |actually |really )?(?:(?:the|a|an) )?(werewolf|wolf|trouble ?maker|robber|tanner|seer|villager|insomniac|drunk|minion|hunter|mason)\b",
            t,
        )
        if (
            m
            and "Identity Declaration" in d["annotation"]
            and g["playerNames"].count(d["speaker"]) == 1
            and d["speaker"] not in seen
            and not re.search(
                r'\b(if|thought|said|wish|sworn|scenario|hypothetically|pretend|think|claim|told|would|saying|maybe|lie|guess)\b|[?"]',
                t,
            )
        ):
            seen.add(d["speaker"])
            yield (j, d, "werewolf" if m[1] == "wolf" else m[1].replace(" ", ""))


def read(root):
    return [
        g
        for s in ["train", "val", "test"]
        for g in json.loads((root / (s + ".json")).read_bytes())
    ]


def partitions(games):
    deny = {n for g in games if part(g) == "test" for n in g["playerNames"]}
    test = [i for i, g in enumerate(games) if part(g) == "test" and list(picks(g))]
    dev = [
        i
        for i, g in enumerate(games)
        if not deny.intersection(g["playerNames"]) and list(picks(g))
    ]
    cal = dev[:32]
    for field in ("playerNames", "video_name"):

        def ids(pool):
            return {
                v
                for i in pool
                for v in (
                    games[i][field] if field == "playerNames" else [games[i][field]]
                )
            }

        if ids(dev) & ids(test):
            raise ValueError("Development/test overlap")
    return dev, cal, test


def records(games, subset):
    out = []
    for i in subset:
        g = games[i]
        for j, d, role in picks(g):
            t = sec(d["timestamp"])
            prior = g["Dialogue"][max(j - 5, 0) : j]
            seat = g["playerNames"].index(d["speaker"])
            text = d["utterance"]
            context = [
                ("Target" if a["speaker"] == d["speaker"] else "Other")
                + ": "
                + a["utterance"]
                for a in prior
            ]
            out.append(
                dict(
                    game=i,
                    source=g["video_name"],
                    seat=seat,
                    n=len(g["playerNames"]),
                    t=t,
                    role=role,
                    context=context,
                    text=text,
                )
            )
    random.Random(191226).shuffle(out)
    return out


def target(g, r):
    roles = g["startRoles"]
    if len(g["playerNames"]) != len(roles) or g["warning"] != "N/A":
        raise ValueError("Invalid game record")
    card = roles[r["seat"]].lower().replace(" ", "")
    if card not in {
        "werewolf",
        "troublemaker",
        "robber",
        "tanner",
        "seer",
        "villager",
        "insomniac",
        "drunk",
        "minion",
        "hunter",
        "mason",
    }:
        raise ValueError("Unknown starting card")
    return int(card != r["role"])


def prompt(r):
    return (
        f"Target seat {r['seat']+1} of {r['n']} from left, elapsed {r['t']} s. Prior dialogue:\n"
        + "\n".join(r["context"])
        + f"\nTARGET CLAIM ({r['role']}): {r['text']}"
    )


def clip(path, output, r):
    output.with_suffix(".txt").write_text(prompt(r), encoding="utf8")
    cap = cv2.VideoCapture(str(path))
    try:
        frames = []
        for dt in [0, 0.65, 1.30, 1.95]:
            cap.set(cv2.CAP_PROP_POS_MSEC, (r["t"] + dt) * 1000)
            ok, im = cap.read()
            if not ok:
                raise ValueError("Frame missing")
            h = len(im)
            frames.append(
                cv2.resize(
                    im[int(0.12 * h) : int(0.51 * h)],
                    (560, 124),
                    interpolation=cv2.INTER_AREA,
                )
            )
        if not cv2.imwrite(str(output.with_suffix(".jpg")), np.vstack(frames)):
            raise OSError("Frame write failed")
    finally:
        cap.release()
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-y",
            "-v",
            "error",
            "-ss",
            str(r["t"] - 1),
            "-i",
            str(path),
            "-t",
            "6",
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-map_metadata",
            "-1",
            str(output.with_suffix(".wav")),
        ],
        check=True,
    )


def digest(folder):
    return hashlib.sha256(
        b"".join(
            hashlib.sha256(f.read_bytes()).digest() for f in sorted(folder.glob("*.*"))
        )
    ).hexdigest()


def prepare(root):
    games = read(root)
    dev, cal, test = partitions(games)
    for key, split in [("C", cal), ("H", test)]:
        dst = root / key
        dst.mkdir(exist_ok=True)
        for n, r in enumerate(records(games, split), 1):
            clip(root / ("g%d.mp4" % r["game"]), dst / f"{n:03d}", r)
        print(key, n, digest(dst), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    prepare(parser.parse_args().root)
