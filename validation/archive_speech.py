"""Run the live English segmenter and decoder on the archive without opening devices."""
import json
import sys
from pathlib import Path
from queue import Queue

from faster_whisper.audio import decode_audio
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from lightman.stream_session import Session, BLOCK


def evaluate():
    session = Session({"language": "en", "model": "small"})
    # Decouple the producer from wall time for this audio-only regression check.
    session.speech_q = Queue()
    clips = {}
    for k, filename in enumerate(("kennedy.mp4", "reagan.mp4", "armstrong.m4a")):
        audio = decode_audio(str(ROOT / "docs/samples" / filename))
        for i in range(0, len(audio), BLOCK):
            block = audio[i : i + BLOCK]
            session.enqueue(
                session.segmenter.add(
                    k * 60000 + i // 16, np.pad(block, (0, BLOCK - len(block)))
                )
            )
        session.enqueue(session.segmenter.finish())
        clips[k] = {"source": filename, "turns": []}
    session.audio_done.set()
    session.speech_loop()
    if session.status["asr"] != "Ready":
        raise RuntimeError(session.status["asr"])
    for turn in session.turns:
        k, start = divmod(turn["start_ms"], 60000)
        clips[k]["turns"].append(
            {
                "start_ms": start,
                "end_ms": turn["end_ms"] - k * 60000,
                "timed_words": sum(w["origin"] == "Whisper" for w in turn["words"]),
                "text": turn["text"],
                "check_audio": turn["uncertain"],
                "checks": turn.get("checks", []),
                "review_words": [
                    dict(
                        start_ms=w["start_ms"] - k * 60000,
                        end_ms=w["end_ms"] - k * 60000,
                        text=w["text"],
                        reason=w["check"],
                    )
                    for w in turn["words"]
                    if w.get("check")
                ],
            }
        )
    if not all(c["turns"] for c in clips.values()):
        raise RuntimeError("An archive recording returned no words")
    for k, clip in clips.items():
        clip["markers"] = [
            dict(start_ms=e["at"] % 60000, label=e["label"])
            for e in session.events
            if e["at"] // 60000 == k
        ]
    return list(clips.values())


if __name__ == "__main__":
    print(json.dumps(evaluate(), ensure_ascii=False, indent=2))
