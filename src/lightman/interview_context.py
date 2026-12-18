"""Alinhamento por início e fim da fala. Silêncio e ambiguidade não viram resposta."""

from bisect import bisect_right
import re
from .factual_memory import FactualMemoryEngine, normalize

MAX_GAP_MS = 8000
QUESTION = re.compile(
    r"^(?:quando|onde|como|quem|por que|qual|quais|quanto|quantos|que horas|a que horas)\b"
)


def question_text(text):
    return "?" in text or bool(QUESTION.match(normalize(text.strip())))


class InterviewContext:
    def __init__(self, enable_llm_async=False):
        self.memory = FactualMemoryEngine(enable_llm_async)
        self.exchanges = []
        self.unknown_turns = 0
        self._pending = None
        self._last_end = -1

    def add(self, turn, *, overlaps_next=False):
        start, end, role = turn["start_ms"], turn["end_ms"], turn["speaker"]
        text = turn["text"].strip()
        turn["response_latency_ms"] = None
        turn["question_start_ms"] = None
        q = None
        entry = dict(start_ms=start, end_ms=end, text=text)
        if role not in ("entrevistador", "entrevistado"):
            self.unknown_turns += 1
        ambiguous = start < self._last_end or overlaps_next
        self._last_end = max(self._last_end, end)
        if self._pending:
            pair = self._pending
            self._pending = None
            delay = start - pair["question"]["end_ms"]
            if delay < 0 or overlaps_next:
                pair["status"] = "overlap"
            elif delay > MAX_GAP_MS:
                pair["status"] = "expired"
            elif role == "entrevistador":
                pair["status"] = "superseded"
            elif (
                role != "entrevistado"
                or ambiguous
                or "?" in re.split(r"(?<=[.!?])\s+", text, maxsplit=1)[0]
            ):
                pair["status"] = "ambiguous"
            else:
                q = pair["question"]
                pair.update(status="linked", response=entry, latency_ms=delay)
                turn.update(response_latency_ms=delay, question_start_ms=q["start_ms"])
        if role == "entrevistador" and question_text(text):
            item = dict(
                question=entry,
                response=None,
                latency_ms=None,
                window_ids=[],
                status="overlap" if ambiguous else "pending",
            )
            self.exchanges.append(item)
            if not ambiguous:
                self._pending = item
        if ambiguous:
            return []
        return self.memory.add_utterance(
            start, role, text, end_ms=end, speaker_id=turn.get("speaker_id"), question=q
        )

    def summary(self, full=False):
        result = self.memory.summary_dict(full=full)
        result.update(
            unknown_turns=self.unknown_turns,
            question_count=len(self.exchanges),
            exchanges=self.exchanges if full else self.exchanges[-4:],
        )
        return result


def contextualize(transcripts, windows=()):
    """Recalcula independentemente do atraso do ASR. Nenhuma chamada de rede."""
    ordered = sorted(
        (dict(t) for t in transcripts), key=lambda t: (t["start_ms"], t["end_ms"])
    )
    tracker = InterviewContext()
    for i, t in enumerate(ordered):
        t.setdefault("speaker", "desconhecido")
        tracker.add(
            t,
            overlaps_next=i + 1 < len(ordered)
            and ordered[i + 1]["start_ms"] < t["end_ms"],
        )
    result = tracker.summary(full=True)
    ends = [w["end_ms"] for w in windows]
    for pair in result["exchanges"]:
        if pair["status"] == "pending":
            pair["status"] = "unanswered"
        answer = pair["response"]
        if answer:
            for i in range(bisect_right(ends, answer["start_ms"]), len(windows)):
                if windows[i]["start_ms"] >= answer["end_ms"]:
                    break
                pair["window_ids"].append(i + 1)
    result["linked_count"] = sum(p["status"] == "linked" for p in result["exchanges"])
    return ordered, result


ROLES = {"P": "entrevistador", "R": "entrevistado", "?": "desconhecido"}


def editable(turns):
    codes = {v: k for k, v in ROLES.items()}
    lines = []
    for t in turns:
        code = codes.get(t.get("speaker"), "?")
        if code == "R" and t.get("speaker_id"):
            code += ":" + t["speaker_id"]
        text = " ".join(t["text"].splitlines())
        lines.append(
            f"{t['start_ms'] / 1000:.3f} | {t['end_ms'] / 1000:.3f} | {code} | {text}"
        )
    return "\n".join(lines)


def text_report(raw):
    """Cópia textual revisada, sem transportar indicadores da análise anterior."""
    turns = []
    for i, line in enumerate(raw.splitlines(), 1):
        if not line.strip():
            continue
        try:
            a, b, code, text = (v.strip() for v in line.split("|", 3))
            if not all(re.fullmatch(r"\d{1,6}(?:[.,]\d{1,3})?", v) for v in (a, b)):
                raise ValueError
            start, end = (round(float(v.replace(",", ".")) * 1000) for v in (a, b))
            if start >= end or not text or len(text) > 5000 or len(turns) >= 5000:
                raise ValueError
            if not re.fullmatch(r"P|\?|R(?::[A-Za-z0-9_-]{1,32})?", code):
                raise ValueError
            role, _, person = code.partition(":")
            turns.append(
                dict(
                    start_ms=start,
                    end_ms=end,
                    speaker=ROLES[role],
                    speaker_id=person,
                    text=text,
                    sentiment="—",
                    emotion_at_moment="—",
                )
            )
        except ValueError:
            raise ValueError(
                f"Linha {i} inválida. Use início | fim | P, R, R:ID ou ? | fala. "
                "Informe segundos em ordem crescente no intervalo, até três casas decimais. "
                "Limite de 5.000 linhas e 5.000 caracteres por fala."
            ) from None
    if not turns:
        raise ValueError("Inclua pelo menos uma fala.")
    tr, context = contextualize(turns)
    return dict(
        version="v11",
        text_only=True,
        source="Transcrição revisada",
        transcripts=tr,
        interview_context=context,
        timeline=[],
        review_windows=[],
        summary=dict(
            total_transcripts=len(tr), reviewable_frames=0, review_coverage_pct=None
        ),
    )
