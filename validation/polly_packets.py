"""Prepare anonymous matched speaker pairs from POLLY (Bai et al., 2022)."""
import argparse
import csv
import hashlib
import io
import random
import re
import subprocess
import wave
import zipfile
from pathlib import Path

import cv2
import numpy as np

CSV_HASH = "5cb2ea3fc9d47ed4e2d4c1b232ffafd0f75a155866636a78a58d024c1b5cd12c"
SEED = 20261220


def eligible(catalog):
    if hashlib.sha256(catalog).hexdigest() != CSV_HASH:
        raise ValueError("Wrong research dataset")
    rows = list(csv.DictReader(io.StringIO(catalog.decode("utf8"))))
    pairs = []
    for speaker in sorted({r["subject_name"] for r in rows}):
        pair = [r for r in rows if r["subject_name"] == speaker]
        if len(pair) != 2 or {r["label"] for r in pair} != {"T", "F"}:
            continue
        if (
            len({r["language"] for r in pair}) != 1
            or "dubbed" in pair[0]["language"].lower()
        ):
            continue
        if any(bool(r["verification_url"]) != (r["label"] == "F") for r in pair):
            continue
        pairs.append(pair)
    if len(pairs) != 68:
        raise ValueError("Wrong population")
    rng = random.Random(SEED)
    rng.shuffle(pairs)
    for pair in pairs:
        rng.shuffle(pair)
    dev = {r["video_url"] for p in pairs[:20] for r in p}
    if dev.intersection(r["video_url"] for p in pairs[20:] for r in p):
        raise ValueError("Shared source across sets")
    return pairs


def write_clip(archive, r, stem):
    key = r["subject_name"] + "_" + r["label"]
    text = archive.read("Transcripts/automated_translation/" + key + ".txt").decode(
        "utf-8-sig"
    )
    text = re.sub(r"(?im)^Unknown\s+\d+:\d+\s*", "", text)
    stem.with_suffix(".txt").write_text(" ".join(text.split()), encoding="utf8")
    path = stem.with_suffix(".mp4")
    path.write_bytes(archive.read("Video/" + key + ".mp4"))
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS)
    duration = cap.get(cv2.CAP_PROP_FRAME_COUNT) / fps
    raw = subprocess.check_output(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(path),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-f",
            "s16le",
            "pipe:1",
        ]
    )
    samples = np.frombuffer(raw, dtype="<i2")
    duration = min(duration, len(samples) / 16000)
    size = min(32000, int(duration * 16000) // 4)
    if size < 8000:
        raise ValueError("Insufficient media")
    frames = []
    chunks = []
    for start in np.linspace(0, duration * 16000 - size, 4, dtype=int):
        chunks.append(samples[start : start + size])
        row = []
        for dt in [0.16, 0.50, 0.84]:
            cap.set(cv2.CAP_PROP_POS_MSEC, (start + size * dt) / 16)
            ok, im = cap.read()
            if not ok:
                raise ValueError("Missing frame")
            row.append(cv2.resize(im, (288, 162), interpolation=cv2.INTER_AREA))
        frames.append(np.hstack(row))
    cap.release()
    if not cv2.imwrite(
        str(stem.with_suffix(".jpg")), np.vstack(frames), [cv2.IMWRITE_JPEG_QUALITY, 92]
    ):
        raise ValueError("Write error")
    with wave.open(str(stem.with_suffix(".wav")), "wb") as f:
        f.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        f.writeframes(np.concatenate(chunks).tobytes())
    return round(duration, 2)


def prepare(root):
    with zipfile.ZipFile(root / "POLLY.zip") as a:
        pairs = eligible(a.read("dataset.csv"))
        for i, pair in enumerate(pairs):
            fold = "development" if i < 20 else "evaluation"
            out = root / fold
            out.mkdir(exist_ok=True)
            # Full clips stay in a private extraction directory.
            for ab, r in zip("AB", pair):
                stem = root / "originals" / f"{i+1:03d}{ab}"
                stem.parent.mkdir(exist_ok=True)
                if (out / (stem.name + ".wav")).exists():
                    continue
                duration = write_clip(a, r, stem)
                for ext in [".txt", ".jpg", ".wav"]:
                    (out / (stem.name + ext)).write_bytes(
                        stem.with_suffix(ext).read_bytes()
                    )
                print(stem.name, duration, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    args = p.parse_args()
    if args.root.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        p.error("Use a private folder outside the repository")
    prepare(args.root)
