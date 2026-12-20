"""Download or verify private research inputs. Never include the media in a release."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen
from werewolf import REVISION, read

BASE = (
    "https://huggingface.co/datasets/bolinlai/Werewolf-Among-Us/resolve/"
    + REVISION
    + "/Youtube/"
)


def verify(folder, download=False):
    expected = json.loads(Path(__file__).with_name("wolf-inputs.json").read_bytes())
    games = None
    for name, digest in expected.items():
        if Path(name).name != name:
            raise ValueError("Invalid local path")
        path = folder / name
        if name.endswith(".json"):
            remote = "split/" + name
        else:
            if games is None:
                games = read(folder)
            game = games[int(name[1:-4])]
            remote = "videos/" + game["video_name"] + "_" + game["Game_ID"] + ".mp4"
        if path.exists():
            data = path.read_bytes()
        elif download:
            with urlopen(BASE + quote(remote), timeout=100) as response:
                data = response.read()
        else:
            raise FileNotFoundError(path)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("Input mismatch: " + name)
        if not path.exists():
            with path.open("xb") as f:
                f.write(data)
    print(len(expected), "verified inputs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument(
        "--download",
        action="store_true",
        help="Download missing files, about 1.3 GB in total",
    )
    args = parser.parse_args()
    if args.folder.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        parser.error("Choose a private directory outside the repository")
    args.folder.mkdir(parents=True, exist_ok=True)
    verify(args.folder, args.download)
