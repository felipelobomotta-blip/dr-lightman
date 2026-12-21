"""Offline comparisons with a user-selected, event-specific reference table."""

import re
from datetime import date
from urllib.parse import urlsplit

from .factual_memory import normalize
from .numeric_claims import extract

# Full matches only. A different verb family or unit defines a different fact.
VERBS = {
    "duration": ("lasted", "took", "flew for", "durou"),
    "count": (
        "had",
        "contained",
        "carried",
        "tinha",
        "tinha ao todo",
        "levava",
        "continha",
    ),
    "cost": ("cost", "custou"),
    "arrival": ("arrived at", "chegou as"),
    "departure": ("departed at", "saiu as"),
}
VERB = {v: k for k, vs in VERBS.items() for v in vs}
UNITS = {
    "duration": {
        "hours": "minutes",
        "hour": "minutes",
        "horas": "minutes",
        "hora": "minutes",
        "minute": "minutes",
        "minutes": "minutes",
        "minuto": "minutes",
        "minutos": "minutes",
        "full hours": "full hours",
        "horas completas": "full hours",
    },
    "cost": {"real": "BRL", "reais": "BRL", "brl": "BRL", "usd": "USD"},
    "count": {
        "items": "items",
        "item": "items",
        "itens": "items",
        "people": "people",
        "pessoas": "people",
        "passengers": "passengers",
        "passageiros": "passengers",
        "boxes": "boxes",
        "caixas": "boxes",
        "tickets": "tickets",
        "ingressos": "tickets",
        "units": "units",
        "unidades": "units",
    },
}
SUBJECT = r"[a-z0-9][a-z0-9_-]*(?: [a-z0-9][a-z0-9_-]*){0,7}"
CLAIM = re.compile(
    rf"({SUBJECT}) ({'|'.join(VERB)}) (?:(\d{{1,9}}) ([a-z]+(?: [a-z]+)?)|([01]\d|2[0-3]):([0-5]\d))",
    re.ASCII,
)
UNSAFE = re.compile(
    r"\b(?:if|se|said|disse|think|acho|maybe|talvez|about|around|roughly|not|never|nao|nunca|no|or|ou|and|e|probably|provavelmente|according|segundo|that|que|actually|correction|corrigindo|did|does|could|can|why|when|where|how|what|quem|quando|como|onde|qual|nenhum|another|other|outro|ontem|yesterday|today|hoje)\b"
)
PRONOUNS = {"it", "ele", "ela"}


def parse(text):
    value = " ".join(normalize(text).split()).removesuffix(".")
    match = CLAIM.fullmatch(value)
    if not match:
        return None
    subject, verb, n, unit, h, m = match.groups()
    if len(subject) > 80 or UNSAFE.search(subject):
        return None
    kind = VERB[verb]
    if h:
        return (
            (subject, kind, "local time", f"{h}:{m}")
            if kind in ("arrival", "departure")
            else None
        )
    canon = UNITS.get(kind, {}).get(unit)
    if not canon:
        return None
    multiplier = 60 if unit in ("hours", "hour", "hora", "horas") else 1
    return subject, kind, canon, str(int(n) * multiplier)


def index_sources(records, *, passages=False):
    if not isinstance(records, list) or len(records) > 250:
        raise ValueError("Invalid reference list")
    index = {}
    for row in records:
        if (
            not isinstance(row, dict)
            or set(row) != {"statement", "source", "as_of"}
            or not all(isinstance(v, str) and 0 < len(v) <= 500 for v in row.values())
        ):
            raise ValueError("Expected statement, source and as_of")
        url = urlsplit(row["source"])
        if (
            url.scheme != "https"
            or not url.hostname
            or url.username is not None
            or re.search(r"[\s\\\x00-\x1f]", row["source"])
            or date.fromisoformat(row["as_of"]).isoformat() != row["as_of"]
        ):
            raise ValueError("Expected HTTPS source and ISO date")
        fact = parse(row["statement"])
        if not fact and passages:
            pieces = extract(row["statement"])
            if len(pieces) == 1 and pieces[0][2] == row["statement"].strip():
                (before, after), number, _ = pieces[0]
                fact = (before + "[…]" + after, "wording", "literal", number)
        if not fact or fact[0] in PRONOUNS:
            raise ValueError("Unsupported reference statement")
        key = fact[:3]
        by_value = index.setdefault(key, {})
        by_value.setdefault(fact[3], row)
    return index


def verify(turns, records, *, memory=True, passages=False):
    """No persistence. Replaying edited turns also retracts old findings."""
    table = index_sources(records, passages=passages)
    timeline = []
    prior = {}
    context = None
    last_end = -1
    for i, t in enumerate(turns):
        speaker = t.get("speaker_id")
        start = t["start_ms"]
        overlap = start < last_end or (
            i + 1 < len(turns) and turns[i + 1]["start_ms"] < t["end_ms"]
        )
        last_end = max(last_end, t["end_ms"])
        previous = context
        context = None
        if (
            overlap
            or t["speaker"] != "entrevistado"
            or not speaker
            or t.get("uncertain")
        ):
            continue
        parsed = parse(t["text"])
        claims = []
        if parsed:
            subject, kind, unit, value = parsed
            inherited = subject in PRONOUNS
            if inherited:
                if (
                    not previous
                    or previous[0] != speaker
                    or start - previous[2] > 30000
                ):
                    continue
                subject = previous[1]
            elif memory:
                context = speaker, subject, t["end_ms"]
            claims.append((subject, kind, unit, value, t["text"], inherited))
        elif passages:
            for (before, after), value, sentence in extract(t["text"]):
                claims.append(
                    (
                        before + "[…]" + after,
                        "wording",
                        "literal",
                        value,
                        sentence,
                        False,
                    )
                )
        for subject, kind, unit, value, sentence, inherited in claims:
            key = subject, kind, unit
            refs = table.get(key, {})
            status = (
                "unknown"
                if not refs
                else "disputed"
                if len(refs) > 1
                else "supported"
                if value in refs
                else "conflict"
            )
            old = prior.get((speaker, key))
            current = {"start_ms": start, "text": sentence, "value": value}
            timeline.append(
                dict(
                    **current,
                    speaker=speaker,
                    subject=subject,
                    relation=kind,
                    unit=unit,
                    inherited=inherited,
                    status=status,
                    sources=list(refs.values())[:2],
                    changed_from=old if old and old["value"] != value else None,
                )
            )
            if memory:
                prior[speaker, key] = current
    return timeline
