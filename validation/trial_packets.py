"""Prepare the 120 public trial examples locally. Never publish the packets."""
from pathlib import Path
import hashlib
import json
import random
import subprocess
import shutil
import sys


def ordered(cache):
    items = json.loads((cache / "trials_metadata.json").read_text(encoding="utf8"))
    items.sort(key=lambda x: x["blind_id"])
    if len({x["blind_id"] for x in items}) != 120 or len(items) != 120:
        raise ValueError("Expected 120 matched trial records")
    random.Random(63519).shuffle(items)
    return items


def build(root, out):
    cache = root / "extracted_trials"
    media = root / "real_life_trial/Real-life_Deception_Detection_2016/Clips"
    out.mkdir(exist_ok=False)
    for i, item in enumerate(ordered(cache), 1):
        folder = out / f"B{(i-1)//30+1}"
        folder.mkdir(exist_ok=True)
        target = folder / f"{i:03d}"
        (source,) = media.glob("*/" + item["clip"])
        shutil.copyfile(
            cache / "grids" / item["blind_id"] / "uniform_grid.jpg",
            target.with_suffix(".jpg"),
        )
        target.with_suffix(".txt").write_text(item["transcript"], encoding="utf8")
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-loglevel",
                "error",
                "-ss",
                str(max(0.0, item["duration_s"] / 2 - 4)),
                "-i",
                str(source),
                "-t",
                "8",
                "-vn",
                "-ac",
                "1",
                "-ar",
                "16000",
                "-map_metadata",
                "-1",
                str(target.with_suffix(".wav")),
            ],
            check=True,
        )
    for i in range(1, 5):
        rows = [
            p.read_text(encoding="utf8") for p in sorted((out / f"B{i}").glob("*.txt"))
        ]
        (out / f"T{i}.json").write_text(
            json.dumps(rows, ensure_ascii=False), encoding="utf8"
        )
    print(
        hashlib.sha256(
            b"".join(
                hashlib.sha256(f.read_bytes()).digest()
                for f in sorted(out.glob("*/*.*"))
            )
        ).hexdigest()
    )


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
