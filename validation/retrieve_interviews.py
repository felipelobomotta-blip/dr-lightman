"""Rebuild the assistance packets from public topics. Results can change by date."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from lightman.sources import lookup  # noqa: E402
from lightman.semantic import annotate  # noqa: E402


def retrieve(row):
    result = lookup(row["query"])
    if result["unavailable"]:
        followup = lookup(row["query"])
        for name in list(result["unavailable"]):
            if name not in followup["unavailable"]:
                result["results"].extend(
                    r for r in followup["results"] if r["provider"] == name
                )
                result["unavailable"].remove(name)
        result["results"] = sorted(result["results"], key=lambda r: -r["hits"])[:8]
    result["results"] = annotate(result["results"], row["claim"])
    return result


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    for row in json.loads((ROOT / "validation/interview-panel.json").read_bytes())[
        "cases"
    ]:
        dest = folder / f"{row['id']}.json"
        if dest.exists():
            continue
        pack = retrieve(row)
        dest.write_bytes(json.dumps(pack, ensure_ascii=False, indent=2).encode())
        print(row["id"], len(pack["results"]), pack["unavailable"], flush=True)
