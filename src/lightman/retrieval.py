"""Local ranking. Only explicit search terms leave the server."""
from collections import Counter
import math
import re
from urllib.parse import urlsplit
from .factual_memory import normalize

STOP = set(
    "the and for that with are have was had who his from their not says would this people about every just our when which very before after more than will were they could that did also into years year all has she her you been last there these some only other said uma com dos das que este como para nao por mais uma seu sua isso ele ela foi".split()
)


def tokens(text):
    items = re.findall(r"\d+(?:[.,]\d+)*%?|[^\W\d_]{3,}", normalize(text))
    return [
        x.removesuffix("%").replace(",", "")
        if x[0].isdigit()
        else x.removesuffix("s")
        if len(x) > 4 and x.endswith("s") and not x.endswith("ss")
        else x
        for x in items
        if x not in STOP
    ]


def rank(documents, query, claim="", limit=8):
    """BM25-style sentence retrieval, coverage of the claim and source diversity."""
    target = set(tokens(query))
    terms = set(tokens(claim)) | target
    numbers = {x for x in terms if x[0].isdigit()}
    corpus = []
    df = Counter()
    for provider, docs in documents.items():
        for title, link, date, body in docs or []:
            head = set(tokens(title))
            units = re.split(r"(?<=[.?!])\s+", body[:65000])
            for i, line in enumerate(units):
                if (
                    not 28 <= len(line) <= 565
                    or "politifact" in (title + " " + line).casefold()
                ):
                    continue
                bag = Counter(tokens(line))
                df.update(bag.keys() & terms)
                if not bag.keys() & terms:
                    continue
                excerpt = line
                if (
                    i + 1 < len(units)
                    and len(line) + len(units[i + 1]) < 440
                    and "politifact" not in units[i + 1].casefold()
                ):
                    excerpt += " " + units[i + 1]
                corpus.append((provider, title, link, date, head, bag, excerpt))
    candidates = []
    n = max(len(corpus), max(df.values(), default=0))
    for provider, title, link, date, head, bag, excerpt in corpus:
        shared = terms & bag.keys()
        anchors = (bag.keys() | head) & target
        if not anchors or not (shared - numbers):
            continue
        if len(target) >= 2 and len(anchors) < 2 and len(shared) < 3:
            continue
        length = sum(bag.values())
        score = sum(
            math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
            * 2.2
            * bag[t]
            / (bag[t] + 1.2 * (0.25 + 0.75 * length / 22))
            for t in sorted(shared)
        )
        score += (
            1.2 * len(anchors) + 0.8 * len(head & target) + 1.8 * len(numbers & shared)
        )
        candidates.append(
            dict(
                provider=provider,
                title=title[:180],
                source=link,
                date=date,
                passage=excerpt,
                hits=len(shared),
                overlap=sorted(shared),
                rank_score=round(score, 4),
            )
        )
    chosen = []
    counts = Counter()
    hosts = Counter()
    while candidates and len(chosen) < limit:
        best = max(
            candidates,
            key=lambda r: r["rank_score"]
            / (1 + counts[r["source"]] + 0.16 * hosts[urlsplit(r["source"]).hostname]),
        )
        candidates.remove(best)
        if counts[best["source"]] >= 2:
            continue
        words = set(tokens(best["passage"]))
        if any(
            len(words & (prev := set(tokens(x["passage"]))))
            / max(1, min(len(words), len(prev)))
            > 0.82
            for x in chosen
        ):
            continue
        counts[best["source"]] += 1
        hosts[urlsplit(best["source"]).hostname] += 1
        chosen.append(best)
    return chosen
