"""Build a local controlled clock challenge from public mission records and footage.
Usage: python validation/shuttle.py DIRECTORY   (requires bs4, ffmpeg, ffprobe)
"""

import hashlib
import json
from pathlib import Path
import random
import re
import subprocess
import sys

WIKI = "https://en.wikipedia.org/wiki/List_of_Space_Shuttle_missions"
IDS = [i for i in range(115, 135) if i != 118]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_table(path):
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(path.read_bytes(), "html.parser")
    times = {}
    for row in soup.select("tr"):
        cells = [" ".join(x.stripped_strings) for x in row.select("td,th")]
        if len(cells) > 6 and cells[2] in [f"STS-{j}" for j in IDS]:
            t = re.search(r"(\d\d:\d\d):\d\d E[DS]T", cells[1])
            times[int(cells[2][4:])] = (t[1], int(cells[4][0]))
    if set(times) != set(IDS):
        raise ValueError("Incomplete reference table")
    return times


def read_launch(path):
    from bs4 import BeautifulSoup

    text = " ".join(BeautifulSoup(path.read_bytes(), "html.parser").stripped_strings)
    t = re.search(
        r"Launch(?:ed| Time| Date)?\s*:.{0,64}?(\d{1,2}):(\d{2})(?::\d\d)?\s*([ap])\.?m",
        text,
        re.I,
    )
    if not t:
        raise ValueError(path)
    return f"{int(t[1])%12+12*(t[3].lower()=='p'):02}:{t[2]}"


def clip(path, out):
    duration = float(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "csv=p=0",
                path,
            ]
        )
    )
    if duration < 10:
        raise ValueError(path)

    def ff(*args):
        subprocess.run(
            ["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", path, *args],
            check=True,
        )

    ff(
        "-vf",
        f"fps=4/{duration},scale=288:180:force_original_aspect_ratio=decrease,pad=288:180:(ow-iw)/2:(oh-ih)/2,tile=2x2",
        "-frames:v",
        "1",
        out.with_suffix(".jpg"),
    )
    ff(
        "-ss",
        str(duration * 0.25),
        "-t",
        "5",
        "-ar",
        "16000",
        "-ac",
        "1",
        out.with_suffix(".wav"),
    )


def build(folder):
    table = read_table(folder / "wiki.html")
    ref = [
        dict(
            statement=f"STS-{j} departed at {table[j][0]}.",
            source=WIKI,
            as_of="2026-12-20",
        )
        for j in IDS
    ]
    (folder / "references.json").write_text(json.dumps(ref, indent=2))
    blind = folder / "blind"
    blind.mkdir(exist_ok=True)
    (blind / "table.txt").write_text(
        "Launch times, Florida local clock HH:MM. List of Space Shuttle missions.\n"
        + "\n".join(r["statement"] for r in ref)
    )
    rng = random.Random(21063)
    order = rng.sample(IDS, len(IDS))
    altered = set(rng.sample(IDS, 9))
    pronoun = set(rng.sample(IDS, 10))
    audit = []
    for i, j in enumerate(order, 1):
        time = read_launch(folder / f"{j}.html")
        offset = rng.choice([-18, -13, -9, -4, 4, 9, 13, 18]) if j in altered else 0
        minutes = (int(time[:2]) * 60 + int(time[3:]) + offset) % 1440
        subject = "It" if j in pronoun else f"STS-{j}"
        turns = [
            f"STS-{j} carried {table[j][1]} people.",
            f"{subject} departed at {minutes//60:02}:{minutes%60:02}.",
        ]
        out = blind / f"{i:02}"
        out.with_suffix(".txt").write_text("\n".join(turns))
        path = folder / f"{j}.mp4"
        clip(path, out)
        audit.append(
            dict(
                id=i,
                mission=j,
                altered=bool(offset),
                pronoun=j in pronoun,
                video=digest(path),
                page=digest(folder / f"{j}.html"),
                packet=[digest(out.with_suffix(s)) for s in (".txt", ".jpg", ".wav")],
            )
        )
    assert len(set(a["video"] for a in audit)) == len(IDS)
    (folder / "key.json").write_text(json.dumps(audit, indent=2))
    for file in ("key.json", "wiki.html", "references.json"):
        print(file, digest(folder / file))


if __name__ == "__main__":
    build(Path(sys.argv[1]))
