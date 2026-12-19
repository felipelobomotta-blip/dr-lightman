"""Mark recognition risks for replay. Never infer intent from speech or movement."""
from math import isfinite

from .factual_memory import NEG, NUMBERS, normalize

# These words can change the meaning of a factual comparison. Word-level
# scores are decoder heuristics. They are not calibrated error probabilities.
NUMERALS = set(NUMBERS).union(
    "one two three four five six seven eight nine ten eleven twelve thirteen "
    "fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty "
    "fifty sixty seventy eighty ninety hundred thousand million trinta quarenta "
    "cinquenta sessenta setenta oitenta noventa cem mil milhao".split()
)
NEGATIONS = NEG.union(
    {
        "without",
        "neither",
        "none",
        "nothing",
        "sem",
        "ninguem",
        "nada",
        "nenhum",
        "nenhuma",
        "wont",
        "isnt",
        "havent",
        "hasnt",
    }
)


def sensitive_token(word, language):
    stripped = normalize(word).strip('.,;:!?()[]" ')
    if any(c.isdigit() for c in stripped) or stripped in NUMERALS:
        return "number"
    if stripped in NEGATIONS or (language == "en" and stripped == "no"):
        return "negation"
    return None


def word_reason(text, prob, language):
    if prob is None or not isfinite(prob) or not 0 <= prob <= 1:
        return "missing word score"
    kind = sensitive_token(text, language)
    if kind and prob < 0.8:
        return f"check {kind}"
    if prob < 0.4:
        return "unclear word"
    return None


def assess_segment(segment, words, language):
    """Return segment-wide warnings and annotate only aligned word spans."""
    reasons = []
    if not isfinite(segment.avg_logprob) or segment.avg_logprob < -0.8:
        reasons.append("weak recognition")
    if not isfinite(segment.no_speech_prob) or segment.no_speech_prob > 0.45:
        reasons.append("possible background sound")
    evidence = [w for w in (segment.words or []) if w.word.strip()]
    if len(evidence) != len(words) or any(
        w["origin"] != "Whisper" or w["text"] != source.word.strip()
        for w, source in zip(words, evidence)
    ):
        reasons.append("no word alignment")
        return reasons
    for w, source in zip(words, evidence):
        reason = word_reason(w["text"], getattr(source, "probability", None), language)
        if reason:
            w["check"] = reason
    return reasons


def mark_turn(turn, reasons):
    turn["checks"] = list(
        dict.fromkeys(
            [*reasons, *(w["check"] for w in turn["words"] if w.get("check"))]
        )
    )
    turn["uncertain"] = bool(turn["checks"])
    return turn
