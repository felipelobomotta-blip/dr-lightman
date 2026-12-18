"""Comparações literais conservadoras de falas. Sem inferência de intenção."""

from __future__ import annotations

import re
import threading
import unicodedata
from collections import defaultdict
from dataclasses import asdict, dataclass, replace
from decimal import Decimal
from typing import List, Optional

NUMBERS = dict(
    zip(
        "zero um dois tres quatro cinco seis sete oito nove dez onze doze treze quatorze quinze dezesseis dezessete dezoito dezenove vinte".split(),
        range(21),
    )
)
NUMBERS.update(uma=1, duas=2, catorze=14)
NUM = r"(?:\d+|" + "|".join(NUMBERS) + r")"
CLOCK = re.compile(
    rf"\b(?:(?:as|at)\s+({NUM})(?!\s*(?:h\b|h\d|horas?\b|:))|"
    r"(\d{1,2})\s*(?:h(?:oras?)?|:)\s*(\d{2})?)"
    r"(?:\s+e\s+(meia|quinze|trinta))?(?:\s+(?:da|de)\s+(manha|tarde|noite|madrugada))?\b"
)
AMOUNT = re.compile(
    r"(?:r\$\s*(\d+(?:\.\d{3})*(?:,\d{1,2})?)(?:\s+reais)?\b|\b(\d+(?:\.\d{3})*(?:,\d{1,2})?)\s+reais\b)"
)
COUNT = re.compile(rf"\b({NUM})\s+(?=[a-z]{{3,}}\b)")
DAY = re.compile(
    r"\b(anteontem|ontem|hoje|amanha|(?:segunda|terca|quarta|quinta|sexta)(?:-feira)?|sabado|domingo|(?:no )?dia \d{1,2}(?:/\d{1,2}(?:/\d{2,4})?)?)\b"
)
NEG = {
    "nao",
    "nunca",
    "jamais",
    "not",
    "never",
    "didnt",
    "dont",
    "wasnt",
    "werent",
    "cannot",
    "cant",
}
SKIP = re.compile(
    r"\b(?:acho|talvez|provavelmente|aproximadamente|quase|cerca de|por volta|mais ou menos|se|seria|teria|poderia|disse|falou|contou|segundo|lembro|certeza|corrigindo|quer dizer|na verdade|ou melhor|mas|porem|so que|nem|nao so|nao apenas|i think|maybe|said|if|approximately|about|probably|perhaps|around|or rather|actually|correction|i mean|almost|roughly|told|according to|could|would|might|im not sure|not only|but)\b"
)
QUESTIONS = {
    "time": "Do both times refer to the same event? What happened at each time?",
    "amount": "What does each amount include? Were these different payments?",
    "quantity": "Which group or stage does each quantity refer to?",
    "polarity": "Which situation were you referring to each time?",
}
LABELS = {
    "time": "Different times",
    "amount": "Different amounts",
    "quantity": "Different quantities",
    "polarity": "Affirmative and negative statements",
}


def normalize(text):
    return (
        "".join(
            c
            for c in unicodedata.normalize("NFD", text.lower())
            if unicodedata.category(c) != "Mn"
        )
        .replace("’", "")
        .replace("'", "")
    )


def number(value):
    return int(value) if value.isdigit() else NUMBERS[value]


@dataclass(frozen=True)
class Proposition:
    key: tuple
    negative: bool
    absolute: bool
    day: str
    clock: str
    amount: str
    count: str


def proposition(text: str) -> Optional[Proposition]:
    s = normalize(text).strip(" .!").strip()
    if not s or SKIP.search(s) or re.search(r'[?;"“”]|\.\s+[a-z]', s):
        return None
    # Resolve explicit English 12-hour times before matching 24-hour forms.
    explicit_times = list(
        re.finditer(r"\b([0-9]{1,2})(?::([0-9]{2}))?\s*([ap])\.?m\b\.?", s)
    )
    if len(explicit_times) > 1:
        return None
    if explicit_times:
        m = explicit_times[0]
        hour, minute = int(m[1]), int(m[2] or 0)
        if not 1 <= hour <= 12 or minute > 59:
            return None
        hour = hour % 12 + 12 * (m[3] == "p")
        s = s[: m.start()] + f"{hour:02}:{minute:02}" + s[m.end() :]
    days, clocks, amounts = DAY.findall(s), list(CLOCK.finditer(s)), AMOUNT.findall(s)
    if max(len(days), len(clocks), len(amounts)) > 1:
        return None
    day = days[0].removeprefix("no ") if days else ""
    s = DAY.sub(" ", s)
    if days and not clocks:
        period = re.search(r"\b(?:de|a|pela) (manha|noite|tarde|madrugada)\b", s)
        if period:
            day += " " + period[1]
            s = s.replace(period[0], " ")
    clock = amount = count = ""
    if clocks:
        raw, hour, mins, extra, period = clocks[0].groups()
        if raw and len(raw) > 9:
            return None
        hour = number(raw or hour)
        mins = int(mins or 0) + {"meia": 30, "quinze": 15, "trinta": 30}.get(extra, 0)
        if hour > 23 or mins > 59 or (period and hour > 12):
            return None
        if period in ("tarde", "noite") and hour < 12:
            hour += 12
        elif period == "madrugada" and hour == 12:
            hour = 0
        clock = f"{hour:02}:{mins:02}"
        s = CLOCK.sub(" ", s)
    if amounts:
        raw = (amounts[0][0] or amounts[0][1]).replace(".", "").replace(",", ".")
        amount = f"{Decimal(raw):.2f}"
        s = AMOUNT.sub(" ", s)
    if re.search(
        r"\b(?:levei|comprei|entreguei|recebi|trouxe|havia|eram|vi|contei|vendi|peguei)\b",
        s,
    ):
        counts = COUNT.findall(s)
        if len(counts) > 1:
            return None
        if counts:
            if len(counts[0]) > 9:
                return None
            count = str(number(counts[0]))
            s = COUNT.sub(" ", s)
    tokens = re.findall(r"[a-z0-9]+", s)
    if sum(t in NEG for t in tokens) > 1:
        return None
    absolute = bool({"nunca", "jamais", "never"} & set(tokens))
    # Preserva sujeito, objetos e qualificadores; "no" em PT é uma preposição.
    key = tuple(
        t
        for t in tokens
        if t not in NEG
        and t
        not in {
            "eu",
            "i",
            "a",
            "o",
            "ao",
            "no",
            "na",
            "as",
            "em",
            "at",
            "the",
            "did",
            "de",
        }
    )
    if len(key) < 2 or not any(len(t) > 2 for t in key):
        return None
    return Proposition(
        key, bool(NEG.intersection(tokens)), absolute, day, clock, amount, count
    )


def extract_facts(text, question):
    """Só usa respostas elípticas quando há uma pergunta vinculada."""
    if re.search(
        r"\b(?:corrigindo|quer dizer|ou melhor|retificando|ele disse|ela disse)\b",
        normalize(text),
    ):
        return
    q = normalize(question["text"]).strip(" ?!.") if question else ""
    q_days = DAY.findall(q)
    if len(q_days) > 1:
        return
    for fragment in re.split(r"(?<=[.!?])\s+", text.strip()):
        if "?" in fragment:
            # A resposta curta seguinte pode se referir à pergunta do próprio falante.
            q, q_days = "", []
            continue
        if not fragment:
            continue
        fact = proposition(fragment)
        short = normalize(fragment).strip(" !.")
        if q and len(q.split()) >= 3:
            # Respostas curtas ficam indexadas pelo texto integral da pergunta,
            # sem presumir que perguntas apenas parecidas tratam do mesmo fato.
            key = ("pergunta", q)
            if (
                short in ("sim", "nao")
                and re.match(
                    r"^(?:voce|o senhor|a senhora|foi|era|havia|tem|tinha)\b", q
                )
                and not NEG.intersection(q.split())
            ):
                fact = Proposition(key, short == "nao", False, "", "", "", "")
            elif re.match(
                r"^(?:que horas|a que horas|qual horario|qual o horario)\b", q
            ) and (
                CLOCK.fullmatch(short) or CLOCK.fullmatch(short.removeprefix("as "))
            ):
                parsed = proposition("resposta curta " + short)
                if parsed:
                    fact = replace(parsed, key=key)
            elif (
                re.match(r"^quant[ao]s\b", q)
                and re.fullmatch(NUM, short)
                and len(short) < 10
            ):
                fact = Proposition(key, False, False, "", "", "", str(number(short)))
        if not fact:
            continue
        if q_days and not fact.day:
            fact = replace(fact, day=q_days[0].removeprefix("no "))
        yield fragment, fact


def compare(a, b):
    if a.key != b.key:
        return None
    if a.day != b.day and not (
        (a.absolute and (not a.day or b.day.startswith(a.day + " ")))
        or (b.absolute and (not b.day or a.day.startswith(b.day + " ")))
    ):
        return None
    differences = [
        k for k in ("clock", "amount", "count") if getattr(a, k) != getattr(b, k)
    ]
    if a.negative != b.negative:
        if not differences or (
            differences == ["clock"]
            and ((a.absolute and not a.clock) or (b.absolute and not b.clock))
        ):
            return "polarity"
        return None
    if a.negative or len(differences) != 1:
        return None
    k = differences[0]
    if not (getattr(a, k) and getattr(b, k)):
        return None
    return {"clock": "time", "amount": "amount", "count": "quantity"}[k]


@dataclass
class FactualClaim:
    timestamp_ms: int
    end_ms: int
    text: str
    speaker_id: str
    fact: Proposition
    question: Optional[dict]
    fragment: str


@dataclass
class ContradictionEvent:
    timestamp_ms: int
    claim_a_ms: int
    claim_a_text: str
    claim_b_ms: int
    claim_b_text: str
    overlap_terms: List[str]
    confidence: float  # peso legado da regra, sem interpretação probabilística
    explanation: str
    source: str = "symbolic_local"
    kind: str = ""
    follow_up: str = ""
    claim_a_end_ms: int = 0
    claim_b_end_ms: int = 0
    question_a: Optional[dict] = None
    question_b: Optional[dict] = None
    speaker_id: str = ""
    fragment_a: str = ""
    fragment_b: str = ""


def same_scope(a, b):
    """Retain qualifiers like locations, people, trips and ordinal numbers."""

    def topic(q):
        words = re.findall(r"[a-z0-9]+", normalize(q["text"]))
        filler = {
            "quando",
            "que",
            "horas",
            "hora",
            "eram",
            "a",
            "as",
            "ao",
            "o",
            "voce",
            "qual",
            "horario",
        }
        return tuple(w for w in words if w not in filler)

    if a.question and b.question:
        if topic(a.question) != topic(b.question):
            return False
    elif a.question or b.question:
        # A generic question can be followed by multiple complete answers.
        terms = topic(a.question or b.question)
        if len(terms) > 1 or any(
            t in {"depois", "antes", "ida", "volta", "outra", "outro"} for t in terms
        ):
            return False
    # "às oito" may refer to 20h. A missing period is not a contradiction.
    if a.fact.clock and b.fact.clock:
        early, late = sorted((a, b), key=lambda c: c.fact.clock)
        lo, hi = early.fact.clock, late.fact.clock
        if lo[3:] == hi[3:] and int(hi[:2]) - int(lo[:2]) == 12:
            if not re.search(
                r"\b(manha|madrugada|meia.noite|a\.?m)\b", normalize(early.fragment)
            ):
                return False
    return True


def make_event(a, b, kind):
    title = LABELS[kind]
    if kind != "polarity":
        attr = {"time": "clock", "quantity": "count", "amount": "amount"}[kind]
        title += f" · {getattr(a.fact, attr)} and {getattr(b.fact, attr)}"
    return ContradictionEvent(
        b.timestamp_ms,
        a.timestamp_ms,
        a.text,
        b.timestamp_ms,
        b.text,
        list(a.fact.key[:5]),
        0.75,
        title,
        kind=kind,
        follow_up=QUESTIONS[kind],
        claim_a_end_ms=a.end_ms,
        claim_b_end_ms=b.end_ms,
        question_a=a.question,
        question_b=b.question,
        speaker_id=b.speaker_id,
        fragment_a=a.fragment,
        fragment_b=b.fragment,
    )


class FactualMemoryEngine:
    def __init__(self, enable_llm_async: bool = False):
        self._lock = threading.Lock()
        self._generation = 0
        self.reset()

    def reset(self):
        with self._lock:
            self._generation += 1
            self._index = defaultdict(dict)
            self._claims = []
            self._contradictions = []

    def add_utterance(
        self,
        timestamp_ms,
        speaker,
        text,
        *,
        end_ms=None,
        speaker_id=None,
        question=None,
    ):
        if speaker != "entrevistado":
            return []
        found = []
        facts = list(extract_facts(text, question))
        if not facts:
            return []
        with self._lock:
            for fragment, fact in facts:
                claim = FactualClaim(
                    timestamp_ms,
                    end_ms if end_ms is not None else timestamp_ms,
                    text.strip(),
                    speaker_id or speaker,
                    fact,
                    question,
                    fragment,
                )
                related = self._index[(claim.speaker_id, fact.key)]
                if fact not in related or not same_scope(related[fact], claim):
                    for prev in reversed(related.values()):
                        if (
                            prev.end_ms > timestamp_ms
                            or prev.timestamp_ms == timestamp_ms
                            or not same_scope(prev, claim)
                        ):
                            continue
                        kind = compare(prev.fact, fact)
                        if kind:
                            event = make_event(prev, claim, kind)
                            found.append(event)
                            self._contradictions.append(event)
                            break
                related.pop(fact, None)
                related[fact] = claim
                self._claims.append(claim)
        return found

    def summary_dict(self, full=False):
        with self._lock:
            events = self._contradictions if full else self._contradictions[-8:]
            return {
                "claims_count": len(self._claims),
                "contradictions_count": len(self._contradictions),
                "recent_claims": [
                    {
                        "t": c.timestamp_ms / 1000,
                        "text": c.text,
                        "negated": c.fact.negative,
                    }
                    for c in self._claims[-6:]
                ],
                "contradictions": [
                    {k: v for k, v in asdict(c).items() if k != "confidence"}
                    for c in events
                ],
            }
