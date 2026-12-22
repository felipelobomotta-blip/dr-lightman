"""Generate a research evidence packet for each blind LIAR2 claim."""
from pathlib import Path
import json
import sys
import hashlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from lightman.retrieval import rank
from lightman.semantic import annotate
from interview_panel import topic


def run(folder):
    blind = folder / "blind"
    for batch in range(4):
        rows = json.loads((blind / f"raw{batch}.json").read_bytes())
        for row in rows:
            documents = json.loads((folder / "cache" / f"{row['n']}.json").read_bytes())
            passages = rank(documents, topic(row["claim"]), row["claim"], 3)
            row["sources"] = annotate(passages, row["claim"])
        path = blind / f"assisted{batch}.json"
        path.write_bytes(json.dumps(rows, ensure_ascii=False).encode())
        print(
            batch,
            hashlib.sha256(path.read_bytes()).hexdigest(),
            sum(bool(r["sources"]) for r in rows),
            flush=True,
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
