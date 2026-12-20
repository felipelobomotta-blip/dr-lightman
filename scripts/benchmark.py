"""Refresh the portable explorer using aggregate counts only."""
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs/benchmark.html"
TAG = '<script id="results" type="application/json">'


def build():
    report = json.loads(
        (ROOT / "reports/courtroom-v17.json").read_text(encoding="utf8")
    )
    fields = (
        "clips",
        "seed42",
        "training_target_15pct",
        "median",
        "target_median",
        "better_splits",
    )
    public = {key: report[key] for key in fields}
    public["study"] = json.loads(
        (ROOT / "reports/astra-v18.json").read_text(encoding="utf8")
    )
    for key in ("cards", "guarded"):
        public[key] = json.loads(
            (ROOT / f"reports/{key}-v19.json").read_text(encoding="utf8")
        )
    public["personal"] = json.loads(
        (ROOT / "reports/personal-v20.json").read_text(encoding="utf8")
    )
    public["margin_curve"] = report["margin_curve"][:13]
    head, tail = PAGE.read_text(encoding="utf8").split(TAG)
    tail = tail.split("</script>", 1)[1]
    return head + TAG + json.dumps(public, separators=(",", ":")) + "</script>" + tail


if __name__ == "__main__":
    PAGE.write_text(build(), encoding="utf8", newline="\n")
