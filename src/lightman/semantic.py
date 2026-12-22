"""Optional local natural language inference. Scores relate sentences, never people."""
from functools import lru_cache
import hashlib
from pathlib import Path
import re
from threading import Lock

from .factual_memory import normalize, SKIP
from .sources import words

MODEL = Path(__file__).resolve().parents[2] / "models" / "nli"
BASE = "https://huggingface.co/onnx-community/multilingual-MiniLMv2-L6-mnli-xnli-ONNX/resolve/ca5daf3d11b6c4b3143b1f4602a2edfb64c3ad7e/"
FILES = {
    "onnx/model_quantized.onnx": "55614f3c7da74184742eaa0006b978744437aa91de9ba4913db42f94d7844a8f",
    "tokenizer.json": "d0091a328b3441d754e481db5a390d7f3b8dabc6016869fd13ba350d23ddc4cd",
}
LOCK = Lock()
REVIEW_THRESHOLD = 0.5


def intact(path, expected):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == expected


@lru_cache(maxsize=1)
def load_model():
    for name, digest in FILES.items():
        if not intact(MODEL / Path(name).name, digest):
            raise ValueError("Invalid weights")
    from tokenizers import Tokenizer
    import onnxruntime as ort

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    opts.inter_op_num_threads = 1
    sess = ort.InferenceSession(
        str(MODEL / "model_quantized.onnx"), opts, providers=["CPUExecutionProvider"]
    )
    return sess, Tokenizer.from_file(str(MODEL / "tokenizer.json"))


def infer(pairs):
    """Use independent examples so quantization does not depend on other turns."""
    if not pairs:
        return []
    import numpy as np

    with LOCK:
        session, tok = load_model()
        scores = []
        for a, b in pairs:
            ids = tok.encode(a, b).ids
            if len(ids) > 500:
                scores.append((0.0, 1.0, 0.0))
                continue
            x = np.asarray([ids], dtype=np.int64)
            logits = session.run(
                ["logits"], {"input_ids": x, "attention_mask": np.ones_like(x)}
            )[0][0]
            probs = np.exp(logits - logits.max())
            scores.append(tuple(map(float, probs / probs.sum())))
    return scores


def eligible(turns, expanded=False):
    high = -1
    for i, t in enumerate(turns):
        overlap = t["start_ms"] < high or (
            i + 1 < len(turns) and turns[i + 1]["start_ms"] < t["end_ms"]
        )
        high = max(high, t["end_ms"])
        s = t["text"]
        if (
            overlap
            or not t.get("speaker_id")
            or t["speaker"] != "entrevistado"
            or t.get("uncertain")
            or not 8 <= len(s) <= 380
            or re.search(r'[?;"“”]', s)
            or (not expanded and re.search(r"\.\s+\w", s))
            or SKIP.search(normalize(s))
        ):
            continue
        yield t


def comparable(a, b):
    x, y = normalize(a), normalize(b)
    if x == y:
        return False
    dates = r"\b(?:19\d\d|20\d\d|today|tomorrow|yesterday|ontem|hoje|amanha|monday|tuesday|wednesday|thursday|friday|saturday|sunday|segunda|terca|quarta|quinta|sexta|sabado|domingo)\b"
    if set(re.findall(dates, x)) != set(re.findall(dates, y)):
        return False

    def keys(s):
        return set(re.findall(r"\b[A-ZÀ-Ý][a-zà-ÿ]{2,}\b", " ".join(s.split()[1:])))

    if keys(a) and keys(b) and not keys(a) & keys(b):
        return False
    return bool(words(x) & words(y))


def candidates_for(turns, expanded=False):
    candidates = []
    by_id = {}
    for t in eligible(turns, expanded):
        older = by_id.setdefault(t["speaker_id"], [])
        for prev in older[-8:]:
            if comparable(prev["text"], t["text"]):
                candidates.append((prev, t))
        older.append(t)
    return candidates[-16:]


def pair_scores(candidates, predict=infer):
    pairs = [(a["text"], b["text"]) for a, b in candidates]
    pred = predict(pairs + [(b, a) for a, b in pairs])
    return [(pred[i], pred[i + len(pairs)]) for i in range(len(pairs))]


def compare_meaning(turns, predict=infer, *, expanded=False):
    candidates = candidates_for(turns, expanded)
    out = []
    for (a, b), (left, right) in zip(
        candidates, pair_scores(candidates, predict), strict=True
    ):

        def negative(t):
            return bool(
                re.search(
                    r"\b(?:never|not|no|without|didnt|dont|wasnt|havent|cannot|cant|nao|nunca|jamais|sem|nenhum)\b",
                    normalize(t["text"]),
                )
            )

        strict = (
            negative(a) != negative(b)
            and max(left[2], right[2]) >= 0.88
            and min(left[2], right[2]) >= 0.15
            and max(left[0], right[0]) < 0.30
        )
        if strict or (expanded and max(left[2], right[2]) >= REVIEW_THRESHOLD):
            out.append(
                dict(
                    exploratory=not strict,
                    speaker=a["speaker_id"],
                    earlier=a["text"],
                    later=b["text"],
                    start=a["start_ms"],
                    end=b["start_ms"],
                )
            )
    return out


def annotate(results, claim, predict=infer):
    if not isinstance(claim, str) or len(claim) > 500:
        raise ValueError("Invalid claim")
    if not claim.strip():
        return results
    probs = predict([(r["passage"], claim) for r in results])
    tagged = []
    for item, (support, _, conflict) in zip(results, probs, strict=True):
        label = "review"
        if len(words(item["passage"]) & words(claim)) >= 2:
            if support >= 0.9:
                label = "possible support"
            if conflict >= 0.9:
                label = "possible conflict"
        tagged.append(dict(item, signal=label))
    return tagged
