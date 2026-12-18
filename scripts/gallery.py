"""Refresh the offline page or pack the verified archive into a single HTML file."""
import argparse
import base64
import hashlib
import json
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"
TAG = '<script type="application/json" id="measurements">'


def embed(path, mime):
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def build(standalone=False):
    head, tail = (DOCS / "gallery.html").read_text(encoding="utf8").split(TAG)
    _, tail = tail.split("</script>", 1)
    items = json.loads((DOCS / "samples/measurements.json").read_text(encoding="utf8"))
    live = json.loads((DOCS / "samples/segmented.json").read_text(encoding="utf8"))
    for key, row in items.items():
        run = next(r for r in live if r["source"] == row["file"])
        row["segmented"] = run["turns"]
        row["markers"] = run["markers"]
        path = DOCS / "samples" / row["file"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
            raise ValueError(f"Recompute measurements for {key}")
        if standalone:
            row["src"] = embed(
                path, "audio/mp4" if path.suffix == ".m4a" else "video/mp4"
            )
    if standalone:
        head = head.replace(
            'src="logo.svg"', 'src="' + embed(DOCS / "logo.svg", "image/svg+xml") + '"'
        )
    payload = json.dumps(items, separators=(",", ":")).replace("<", "\\u003c")
    return head + TAG + payload + "</script>" + tail


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--standalone", type=Path)
    args = parser.parse_args()
    html = build(bool(args.standalone))
    (args.standalone or DOCS / "gallery.html").write_text(
        html, encoding="utf8", newline="\n"
    )
