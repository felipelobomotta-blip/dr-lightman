"""Recompute the three archival examples offline after Setup.cmd."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def measure(path, model):
    import av
    from faster_whisper.audio import decode_audio
    from lightman.scope import acoustic
    from lightman.stream_models import Vision

    audio = decode_audio(str(path), sampling_rate=16000)
    samples, _ = acoustic(audio)
    with av.open(str(path)) as media:
        if media.streams.video:
            with Vision() as camera:
                for frame in media.decode(video=0):
                    i = round(frame.time * 25)
                    view = camera.inspect(frame.to_ndarray(format="bgr24"), i * 40)
                    if 0 <= i < len(samples) and view["face"]:
                        samples[i].extend(view["face"][:2])
    segments, _ = model.transcribe(
        audio,
        language="en",
        beam_size=5,
        word_timestamps=True,
        condition_on_previous_text=False,
    )
    words = [
        [round(w.start, 2), round(w.end, 2), w.word.strip()]
        for seg in segments
        for w in seg.words
        if w.word.strip()
    ]
    return dict(
        file=path.name,
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        seconds=round(len(audio) / 16000, 3),
        samples=samples,
        words=words,
    )


def main():
    from faster_whisper import WhisperModel

    model = WhisperModel(
        str(ROOT / "models/whisper-small"),
        device="cpu",
        compute_type="int8",
        cpu_threads=4,
        local_files_only=True,
    )
    clips = {}
    for name in ("kennedy.mp4", "reagan.mp4", "armstrong.m4a"):
        path = ROOT / "docs/samples" / name
        item = clips[path.stem] = measure(path, model)
        print(
            name,
            item["seconds"],
            sum(len(s) == 4 for s in item["samples"]),
            item["words"],
            flush=True,
        )
    target = ROOT / "docs/samples/measurements.json"
    target.write_text(json.dumps(clips, separators=(",", ":")) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
