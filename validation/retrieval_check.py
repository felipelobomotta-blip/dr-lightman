"""Blind candidate generation and paired document retrieval on BeIR SciFact."""

from collections import Counter, defaultdict
import csv
import json
import math
from pathlib import Path
import sys

import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from lightman import retrieval, sources
from interview_panel import topic


def check(folder):
    docs = {
        str(r["_id"]): (r["title"], r["text"])
        for r in pq.read_table(folder / "corpus.parquet").to_pylist()
    }
    queries = {
        str(r["_id"]): r["text"]
        for r in pq.read_table(folder / "queries.parquet").to_pylist()
    }
    gold = defaultdict(set)
    with (folder / "qrels.tsv").open() as source:
        for row in csv.DictReader(source, delimiter="\t"):
            if int(row["score"]) > 0:
                gold[row["query-id"]].add(row["corpus-id"])
    assert len(gold) == 300 and len(docs) == 5183
    index = defaultdict(list)
    for key, (title, body) in docs.items():
        for term in set(retrieval.tokens(title + " " + body)):
            index[term].append(key)

    def retrieve(claim):
        query = topic(claim)
        weights = Counter()
        for term in sorted(set(retrieval.tokens(query))):
            ids = index[term]
            weight = math.log((1 + len(docs)) / (1 + len(ids)))
            for key in ids:
                weights[key] += weight
        pool = [(docs[k][0], k, "", docs[k][1]) for k, _ in weights.most_common(9)]
        old = [
            (n, k) for _, k, _, body in pool for n, _ in sources.passages(body, query)
        ]
        baseline = [k for _, k in sorted(old, key=lambda pair: -pair[0])[:3]]
        updated = [
            r["source"] for r in retrieval.rank({"paper": pool}, query, claim, limit=3)
        ]
        return weights.most_common(9), baseline, updated

    results = []
    for qid, gold_ids in gold.items():
        pool, baseline, updated = retrieve(queries[qid])

        def rr(ids):
            return next((1 / i for i, k in enumerate(ids, 1) if k in gold_ids), 0)

        results.append((bool(rr([k for k, _ in pool])), rr(baseline), rr(updated)))
    return dict(
        queries=len(results),
        candidate_hits=sum(a for a, _, _ in results),
        previous_hits_at_3=sum(b > 0 for _, b, _ in results),
        revised_hits_at_3=sum(c > 0 for _, _, c in results),
        previous_mrr_at_3=sum(b for _, b, _ in results) / len(results),
        revised_mrr_at_3=sum(c for _, _, c in results) / len(results),
        wins=sum(b == 0 < c for _, b, c in results),
        losses=sum(c == 0 < b for _, b, c in results),
    )


if __name__ == "__main__":
    print(json.dumps(check(Path(sys.argv[1])), indent=2))
