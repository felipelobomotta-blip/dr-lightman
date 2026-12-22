"""Audit a complete local recording and recompute the two-pass numeric check."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from lightman.quote import corroborate
from align_recordings import offset

TIME = r"(\d{1,2}):(\d\d):(\d\d)[,.](\d\d\d)"


def seconds(h, m, s, ms):
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000


def parse(path):
    raw = path.read_text(encoding="utf-8-sig", errors="replace").replace("\r", "")
    pattern = TIME + r"\s+-->\s+" + TIME + r"[^\n]*\n(.*?)(?:\n\s*\n|\Z)"
    for match in re.finditer(pattern, raw, re.S):
        fields = match.groups()
        text = " ".join(re.sub(r"<[^>]*>", "", fields[8]).split())
        yield seconds(*fields[:4]), seconds(*fields[4:8]), text


def verify(path, row):
    with path.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != row["sha256"]:
            raise ValueError("Media digest mismatch")
    args = [
        "ffmpeg",
        "-nostdin",
        "-loglevel",
        "error",
        "-nostats",
        "-threads",
        "1",
        "-i",
        str(path.resolve()),
        "-map",
        "0:v:0",
        "-map",
        "0:a:0",
        "-threads",
        "1",
        "-progress",
        "pipe:1",
        "-f",
        "null",
        "-",
    ]
    proc = subprocess.run(args, capture_output=True, check=True, timeout=300)
    stats = dict(
        line.split("=", 1) for line in proc.stdout.decode().splitlines() if "=" in line
    )
    if stats["progress"] != "end" or int(stats["frame"]) < 1:
        raise ValueError("Incomplete decoding")
    return dict(
        frames=int(stats["frame"]),
        end_us=int(stats["out_time_us"]),
        diagnostics=len(proc.stderr),
    )


def read_window(model, path, row, pre=3, post=3, shift=0):
    start = max(0, row["time"] + shift - pre)
    duration = row["end"] + shift + post - start
    with TemporaryDirectory() as folder:
        clip = Path(folder) / "check.wav"
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-loglevel",
                "error",
                "-ss",
                str(start),
                "-threads",
                "1",
                "-i",
                str(path.resolve()),
                "-t",
                str(duration),
                "-vn",
                "-ac",
                "1",
                "-ar",
                "16000",
                "-f",
                "wav",
                str(clip),
            ],
            check=True,
            timeout=60,
        )
        segments, _ = model.transcribe(
            str(clip),
            language="en",
            beam_size=3,
            condition_on_previous_text=False,
            temperature=0,
        )
        return " ".join(segment.text for segment in segments)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("id", type=int, choices=range(1, 181), metavar="1..180")
    parser.add_argument("media", type=Path)
    parser.add_argument("--captions", type=Path)
    parser.add_argument("--cpu", action="store_true")
    args = parser.parse_args()
    row = json.loads((ROOT / "validation/recording-readings.json").read_bytes())[
        args.id - 1
    ]
    print(verify(args.media, row))
    from faster_whisper import WhisperModel

    model = WhisperModel(
        str(ROOT / "models/whisper-small"),
        device="cpu" if args.cpu else "cuda",
        compute_type="int8" if args.cpu else "int8_float16",
        cpu_threads=3,
    )
    short = read_window(model, args.media, row)
    wide = read_window(model, args.media, row, pre=11)
    print("Local check", corroborate(short, wide, row["options"]))
    if args.captions:
        cues = list(parse(args.captions))
        delta = offset(cues, wide, row["time"], row["end"], row["seconds"])
        print("Estimated offset in seconds", delta)
        if delta is not None:
            fixed = read_window(model, args.media, row, 6, 6, delta)
            print("Timing diagnostic", corroborate(fixed, fixed, row["options"]))


if __name__ == "__main__":
    main()
