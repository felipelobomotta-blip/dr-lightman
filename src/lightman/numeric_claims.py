"""Surface numeric passages for review. Keep all wording around a single number."""
import re

from .factual_memory import normalize, SKIP

NUMBER = re.compile(r"\d+(?:[.,]\d+)*", re.ASCII)
SKIP_CONTEXT = re.compile(
    r"\b(?:not|never|no one|nao|nunca|nem|cannot|cant|dont|wouldnt|didnt|isnt|"
    r"may|might|what|how|why|when|where|whether|did|could|quem|como|quando|onde|qual|"
    r"ontem|hoje|amanha|today|yesterday|tomorrow|another|other|last|next|"
    r"agora|now|then|este|esta semana|neste|this|that|these|those|"
    r"at least|at most|up to|nearly|more than|less than|mais de|menos de|"
    r"correction|correcting|corrigindo|reportedly|suggested|claimed|claims|estimated)\b"
)


def extract(text):
    """Return literal candidates only. No entity inference, conversion or semantic entailment."""
    if re.search(r'["“”«»]', text):
        return []
    results = []
    for sentence in re.split(r"(?<=[.!?])\s+|[\n\r]+", text):
        sentence = sentence.strip()
        if not 12 <= len(sentence) <= 320 or any(c in sentence for c in "?!;"):
            continue
        cleaned = " ".join(sentence.casefold().removesuffix(".").split())
        plain = normalize(cleaned)
        if SKIP.search(plain) or SKIP_CONTEXT.search(plain):
            continue
        nums = list(NUMBER.finditer(cleaned))
        if len(nums) != 1 or len(re.findall(r"[a-z]{2,}", plain)) < 4:
            continue
        match = nums[0]
        before = cleaned[: match.start()]
        after = cleaned[match.end() :]
        if (
            len(match[0]) > 18
            or not re.search(r"[a-z]{2,}", normalize(before))
            or re.search(r"[\w:/+.-]$", before)
            or re.match(r"[\w:/+-]", after)
            or re.match(r"\s*(?:or|ou|to|a)\s+\d", after)
        ):
            continue
        results.append(((before, after), match[0], sentence))
    return results
