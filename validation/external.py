"""External check on the first 12 distinct sentence IDs in the pinned PT-BR test tar."""

import argparse
import hashlib
import io
import json
from pathlib import Path
from queue import Queue
import sys
import tarfile
import urllib.request
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from lightman.stream_session import BLOCK, Session, Segmenter
from faster_whisper.audio import decode_audio
from ptbr import words, distance

REV = "70bb2e84b976b7e960aa89f1c648e09c59f894dd"
URL = f"https://huggingface.co/datasets/google/fleurs/resolve/{REV}/data/pt_br/"


def evaluate():
    with urllib.request.urlopen(URL + "test.tsv", timeout=60) as r:
        labels = {
            line[1]: line
            for line in (
                s.split("\t") for s in r.read().decode("utf-8-sig").splitlines()
            )
        }
    rows = []
    seen = set()
    session = Session({"language": "pt", "model": "small"})
    session.speech_q = Queue()
    with (
        urllib.request.urlopen(URL + "audio/test.tar.gz", timeout=90) as response,
        tarfile.open(fileobj=response, mode="r|gz") as tar,
    ):
        for f in tar:
            name = Path(f.name).name
            if not f.isfile() or name not in labels:
                continue
            row = labels[name]
            if row[0] in seen:
                continue
            if not 0 < f.size < 8_000_000:
                raise ValueError(name)
            raw = tar.extractfile(f).read()
            samples = decode_audio(io.BytesIO(raw), sampling_rate=16000)
            if len(samples) >= 60 * 16000:
                raise ValueError("Clip too long")
            seg = Segmenter(session.segmenter.limit)
            for pos in range(0, len(samples), BLOCK):
                block = samples[pos : pos + BLOCK]
                session.enqueue(
                    seg.add(
                        60000 * len(rows) + pos // 16,
                        np.pad(block, (0, BLOCK - len(block))),
                    )
                )
            session.enqueue(seg.finish())
            seen.add(row[0])
            rows.append((row[0], hashlib.sha256(raw).hexdigest(), words(row[2])))
            if len(rows) == 12:
                break
    if len(rows) != 12:
        raise RuntimeError("Incomplete sample")
    print("12 clips read. Running ASR", flush=True)
    session.audio_done.set()
    session.speech_loop()
    if (
        session.status["asr"] != "Pronto"
        or not session.speech_q.empty()
        or len(session.turns) >= session.turns.maxlen
    ):
        raise RuntimeError("Incomplete decode")
    scores = []
    for i, (sid, h, ref) in enumerate(rows):
        hyp = words(
            " ".join(t["text"] for t in session.turns if t["start_ms"] // 60000 == i)
        )
        scores.append(
            dict(id=sid, sha256=h, ref=len(ref), hyp=len(hyp), edits=distance(ref, hyp))
        )
    total = sum(x["ref"] for x in scores)
    errs = sum(x["edits"] for x in scores)
    return dict(
        summary=dict(
            corpus="Google FLEURS pt_br test",
            revision=REV,
            model="small",
            recordings=len(rows),
            words=total,
            edits=errs,
            wer=round(100 * errs / total, 2),
        ),
        rows=scores,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    data = evaluate()
    print(data["summary"])
    args.out.write_text(json.dumps(data, indent=2), encoding="utf8")
