"""Reproduz o áudio MuPe com a segmentação e o ASR da captura, sem simular a carga da câmera."""

from pathlib import Path
from queue import Queue
import argparse
import hashlib
import json
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "validation")]
from ptbr import select, segments, words, distance
from lightman.stream_session import Session, Segmenter, BLOCK
from faster_whisper.audio import decode_audio


def run(folder, model, output, later=False):
    baseline = json.loads(
        (ROOT / "reports/validacao-ptbr.json").read_text(encoding="utf8")
    )
    rows = []
    # Fila sem limite para medir erros do reconhecedor, sem descartar trechos por lentidão.
    session = Session({"language": "pt", "model": model})
    session.speech_q = Queue()
    stride = 60000
    files = (
        baseline["rows"]
        if not later
        else [
            r
            for r in baseline["rows"]
            if r["id"] in ("AL1", "ES1", "MS1", "PE1", "RJ1", "SE1")
        ]
    )
    for i, item in enumerate(files):
        sid = item["id"]
        grid = next(folder.rglob(sid + "_OUTPUT_revised.TextGrid"))
        wav = grid.with_name(sid + ".wav")
        raw = grid.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == item["grid_sha256"]
        assert hashlib.sha256(wav.read_bytes()).hexdigest() == item["wav_sha256"]
        clips = segments(
            raw.decode(
                "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
            )
        )
        start = (
            next(
                (
                    a
                    for a, _, _, _ in clips
                    if a >= 150 and not any(c < a < d for c, d, _, _ in clips)
                ),
                None,
            )
            if later
            else 0
        )
        end, ref, _ = select(clips, start)
        assert (later or len(ref) == item["words"]) and end - start < 55
        signal = decode_audio(str(wav), sampling_rate=16000)[
            round(start * 16000) : round(end * 16000)
        ]
        seg = Segmenter(session.segmenter.limit)
        for pos in range(0, len(signal), BLOCK):
            block = signal[pos : pos + BLOCK]
            if len(block) < BLOCK:
                block = np.pad(block, (0, BLOCK - len(block)))
            session.enqueue(seg.add(i * stride + pos // 16, block))
        session.enqueue(seg.finish())
        rows.append((sid, ref))
    from collections import deque

    session.turns = deque()
    session.audio_done.set()
    import time

    print(
        "ASR",
        model,
        "later" if later else "first",
        len(rows),
        "files",
        session.speech_q.qsize(),
        "blocks",
        flush=True,
    )
    t0 = time.monotonic()
    session.speech_loop()
    if session.status["asr"] != "Pronto" or not session.speech_q.empty():
        raise RuntimeError(session.status["asr"])
    scores = []
    for i, (sid, ref) in enumerate(rows):
        hyp = words(
            " ".join(t["text"] for t in session.turns if t["start_ms"] // stride == i)
        )
        scores.append(
            dict(id=sid, ref=len(ref), hyp=len(hyp), edits=distance(ref, hyp))
        )
    total = sum(s["ref"] for s in scores)
    edits = sum(s["edits"] for s in scores)
    result = dict(
        model=model,
        later=later,
        filtered=session.status["filtered"],
        elapsed_seconds=round(time.monotonic() - t0, 2),
        setting="segmented offline replay with live ASR, no queue drops, no camera",
        recordings=len(scores),
        words=total,
        edits=edits,
        wer=round(100 * edits / total, 2),
    )
    print(result, flush=True)
    output.write_text(
        json.dumps(dict(summary=result, rows=scores), indent=2), encoding="utf8"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--model", choices=["tiny", "base", "small"], default="small")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--later", action="store_true")
    args = p.parse_args()
    run(args.folder, args.model, args.out, args.later)
