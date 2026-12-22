"""Fetch the two pinned optional multilingual NLI files. No interviews are sent."""
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import sys
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from lightman.semantic import BASE, FILES, MODEL, intact


def main():
    MODEL.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=MODEL) as temp:
        for name, digest in FILES.items():
            target = MODEL / Path(name).name
            if target.is_file() and intact(target, digest):
                continue
            path = Path(temp) / target.name
            with urlopen(BASE + name, timeout=120) as src, path.open("wb") as out:
                shutil.copyfileobj(src, out)
            if not intact(path, digest):
                raise ValueError("Model hash mismatch")
            path.replace(target)
    print("Verified local NLI files.")


if __name__ == "__main__":
    main()
