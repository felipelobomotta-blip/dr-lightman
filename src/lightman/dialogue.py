"""Specialized pair classifier. No identity, speaker history or per-person weights."""
import json
from functools import lru_cache
import math
from pathlib import Path
import re

from .factual_memory import normalize
from .semantic import infer

WEIGHTS = Path(__file__).with_name("dialogue_weights.json")
STOP = set(
    "the and was for with that are you have from would this what were when about here your how like just some really very well did had been they than them out there can their has which but not now yes too also she his her its one only get dont never".split()
)
NEG = re.compile(
    r"\b(?:not|without|cannot|no|never|none|nothing|nobody|neither|hardly|nowhere|\w+nt|nao|nunca|jamais|sem|nenhum)\b"
)
TIME = re.compile(
    r"\b(?:19\d\d|20\d\d|today|tomorrow|yesterday|ontem|hoje|amanha|monday|tuesday|wednesday|thursday|friday|saturday|sunday|segunda|terca|quarta|quinta|sexta|sabado|domingo)\b"
)


def clean(s):
    return normalize(re.sub(r"\s*['’]\s*", "'", s)).strip()


def tokens(s):
    return {w for w in re.findall(r"\w+", s) if len(w) > 2 and w not in STOP}


def eligible(t):
    s = t["text"]
    return (
        t.get("speaker_id")
        and t["speaker"] == "entrevistado"
        and not t.get("uncertain")
        and 5 <= len(s) <= 380
        and not re.search(
            r'["“”]|^(?:maybe|if |perhaps|talvez|se |did you|are you|what |where |how |why |do you)|\?\s*$',
            s.strip(),
            re.I,
        )
    )


def select(older, current):
    """Restrict to at most two topically closest prior answers, using words only."""
    b = clean(current["text"])
    y = tokens(b)
    candidates = []
    for a in reversed(older[-8:]):
        s = clean(a["text"])
        if s == b or set(TIME.findall(s)) != set(TIME.findall(b)):
            continue
        x = tokens(s)
        score = len(x & y) / max(1, len(x | y))
        if score or not candidates:
            candidates.append((score, a))
    return [(a, current) for _, a in sorted(candidates, key=lambda x: -x[0])[:2]]


def features(a, b, p, q):
    x, y = clean(a), clean(b)
    u, v = tokens(x), tokens(y)
    common = len(u & v)
    shared = common / max(1, len(u | v))
    neg = bool(NEG.search(x)) != bool(NEG.search(y))

    def nums(s):
        return set(re.findall(r"\b\d+\b", s))

    left, right = nums(x), nums(y)
    differ = bool(left and right and left != right)
    high = max(p[2], q[2])
    low = min(p[2], q[2])
    ent = max(p[0], q[0])
    return [
        high,
        low,
        high * low,
        ent,
        min(p[0], q[0]),
        min(p[1], q[1]),
        max(p[1], q[1]),
        int(neg),
        int(differ),
        int(bool(common)),
        shared,
        min(4, common) / 4,
        common / max(1, min(len(u), len(v))),
        shared * high,
        neg * high,
        neg * shared,
        ent * shared,
        math.log((high + 1e-4) / (1.0001 - high)),
        math.log((low + 1e-4) / (1.0001 - low)),
    ]


def vectors(pairs, predict=infer):
    inp = [(a["text"], b["text"]) for a, b in pairs]
    probs = predict(inp + [(b, a) for a, b in inp])
    return [
        features(a, b, probs[i], probs[i + len(inp)]) for i, (a, b) in enumerate(inp)
    ]


@lru_cache(maxsize=1)
def weights():
    return json.loads(WEIGHTS.read_bytes())


def value(x, model):
    return model["bias"] + sum(
        a * b for a, b in zip(model["coefficients"], x, strict=True)
    )


def compare(turns, *, expanded=False, predict=infer):
    active = {}
    pairs = []
    high = -1
    for i, t in enumerate(turns):
        overlap = t["start_ms"] < high or (
            i + 1 < len(turns) and turns[i + 1]["start_ms"] < t["end_ms"]
        )
        high = max(high, t["end_ms"])
        if overlap or not eligible(t):
            continue
        previous = active.setdefault(t["speaker_id"], [])
        pairs.extend(select(previous, t))
        previous.append(t)
    pairs = pairs[-16:]
    if not pairs:
        return []
    model = weights()
    out = {}
    for (a, b), x in zip(pairs, vectors(pairs, predict), strict=True):
        score = value(x, model)
        if score < model["broad" if expanded else "strict"]:
            continue
        key = (b["speaker_id"], b["start_ms"])
        if key not in out or score > out[key][0]:
            out[key] = (
                score,
                dict(
                    speaker=key[0],
                    earlier=a["text"],
                    later=b["text"],
                    start=a["start_ms"],
                    end=b["start_ms"],
                    exploratory=score < model["strict"],
                ),
            )
    return [item for _, item in out.values()]
