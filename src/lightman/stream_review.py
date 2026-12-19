"""Revisão da janela ao vivo, sem escrever som, quadros ou texto no disco."""

import base64
from bisect import bisect_left
from fractions import Fraction
import io
import json
import numpy as np
from .stream_session import audio_window, ROOT, WINDOW
from .scope import enrich
from .studio_engine import bundle, make_turn, voice_groups


def resample(frames, start, end):
    times = [r[0] for r in frames]
    for t in range(start, end, 40):
        i = bisect_left(times, t)
        if i == len(times) or (i and t - times[i - 1] <= times[i] - t):
            i -= 1
        yield t - start, frames[i], abs(times[i] - t)


def mux(frames, audio, start, end):
    import av, cv2

    buf = io.BytesIO()
    trace = []
    with av.open(buf, "w", format="mp4") as sink:
        src = cv2.imdecode(np.frombuffer(frames[0][1], np.uint8), cv2.IMREAD_COLOR)
        video = sink.add_stream("libx264", rate=25)
        video.height, video.width = src.shape[:2]
        video.pix_fmt = "yuv420p"
        video.options = {"preset": "ultrafast", "crf": "25", "threads": "2"}
        sound = sink.add_stream("aac", rate=16000)
        sound.layout = "mono"
        sound.bit_rate = 64000
        previous = None
        for index, (ms, item, distance) in enumerate(resample(frames, start, end)):
            t, jpg, marks, jaw = item
            if previous != t:
                src = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)
                previous = t
            if distance > 160:
                trace.append([ms, None, None, None])
                img = np.zeros_like(src)
            else:
                trace.append([ms, None, jaw, marks])
                img = src
            f = av.VideoFrame.from_ndarray(img, format="bgr24")
            f.pts = index
            f.time_base = Fraction(1, 25)
            for packet in video.encode(f):
                sink.mux(packet)
            block = audio[index * 640 : (index + 1) * 640]
            if block.size:
                a = av.AudioFrame.from_ndarray(
                    block.reshape(1, -1), format="fltp", layout="mono"
                )
                a.pts = index * 640
                a.sample_rate = 16000
                a.time_base = Fraction(1, 16000)
                for packet in sound.encode(a):
                    sink.mux(packet)
        for codec in (video, sound):
            for packet in codec.encode():
                sink.mux(packet)
    return buf.getvalue(), trace


def review(session, roles=None):
    with session.lock:
        frames = list(session.frames)
        blocks = list(session.blocks)
        phrases = list(session.turns)
        sync = list(session.sync)
        motions = [e for e in session.events if e.get("kind") == "motion"]
        stats = dict(session.status)
    if not frames or not blocks:
        raise ValueError("Wait for the first frame with sound.")
    end = min(frames[-1][0] + 40, blocks[-1][0] + 100)
    start = max(frames[0][0], blocks[0][0], end - WINDOW)
    if end - start < 1000:
        raise ValueError("At least one second of video and audio is required.")
    audio = audio_window(blocks, start, end)
    raw, trace = mux(frames, audio, start, end)
    for a, b, score in sync:
        for i in range(
            max(0, (a - start + 39) // 40), min(len(trace), (b - start) // 40 + 1)
        ):
            if trace[i][3]:
                trace[i][1] = score
    turns = []
    roles = roles or {}
    for t in phrases:
        words = [
            dict(w, start_ms=w["start_ms"] - start, end_ms=w["end_ms"] - start)
            for w in t["words"]
            if start <= w["start_ms"] < w["end_ms"] <= end
        ]
        if words:
            turn = make_turn(words)
            role = roles.get(f"{t['start_ms']}-{t['end_ms']}")
            turn["uncertain"] = bool(t.get("uncertain")) or len(words) != len(
                t["words"]
            )
            turn["checks"] = list(t.get("checks") or [])
            if len(words) != len(t["words"]):
                turn["checks"].append("partial turn")
            if role and not turn["uncertain"]:
                turn.update(role=role[0], voice="3" if role == "P" else role[-1])
            turns.append(turn)
    warnings = []
    if stats.get("filtered"):
        warnings.append(
            f"{stats['filtered']} audio segments suppressed by the transcript filter."
        )
    if any(t["uncertain"] for t in turns):
        warnings.append("Check flagged turns before comparing.")
    if stats["missed"] or stats["delayed"]:
        warnings.append("There were gaps in audio or transcription.")
    if not session.speech_done.is_set():
        warnings.append("Partial transcript at shutdown.")
    if not turns:
        warnings.append(
            "No words transcribed. Visual and audio review remain available."
        )
    engine = "WeSpeaker · approximate grouping"
    manual = any(t["role"] != "?" for t in turns)
    if manual:
        engine = "Manual assignment · verify remaining turns"
    elif turns:
        try:
            voice_groups(audio, turns)
        except Exception:
            engine = "Unassigned voices"
            warnings.append("Unable to group voices.")
    data = bundle(audio, turns, engine)
    if manual:
        from .interview_context import text_report

        lines = []
        for t in turns:
            role = "R:" + t["voice"] if t["role"] == "R" else t["role"]
            text = " ".join(t["text"].splitlines())
            lines.append(
                f"{t['start_ms'] / 1000:.3f} | {t['end_ms'] / 1000:.3f} | {role} | {text}"
            )
        data["pairs"] = text_report("\n".join(lines))["interview_context"][
            "contradictions"
        ]
    data.update(
        live=True,
        live_model=stats["voiceModel"],
        trace=trace,
        from_ms=start,
        warnings=warnings,
        live_demo=session.demo,
        video=dict(
            status="MediaPipe · TalkNet by window",
            frames=len(trace),
            scored=sum(t[1] is not None for t in trace),
            positive=sum((t[1] or 0) > 0 for t in trace),
        ),
    )
    enrich(data, audio)
    events = data["scope"]["events"]
    for e in motions:
        if start <= e["onset"] and e["end"] <= end:
            events.append(
                dict(
                    e,
                    at=e["at"] - start,
                    onset=e["onset"] - start,
                    end=e["end"] - start,
                )
            )
    events.sort(key=lambda e: e["at"])
    data.update(
        version=15, sound="data:video/mp4;base64," + base64.b64encode(raw).decode()
    )
    page = (ROOT / "src/lightman/studio.html").read_text(encoding="utf8")
    return page.replace(
        "__SESSION__",
        json.dumps(
            data, ensure_ascii=False, allow_nan=False, separators=(",", ":")
        ).replace("<", "\\u003c"),
    )
