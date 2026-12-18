"""Medições descritivas sincronizadas. Sem inferência de emoção ou veracidade."""

import re
from collections import defaultdict
import numpy as np

STEP = 40
SAMPLE_RATE = 16000


def acoustic(audio):
    """Energia RMS a cada 10 ms e autocorrelação normalizada em janelas de 64 ms."""
    a = np.asarray(audio, dtype=np.float32)
    blocks = a[: len(a) // 160 * 160].reshape(-1, 160)
    levels = 10 * np.log10(np.maximum(1e-10, np.mean(blocks**2, axis=1)))
    quiet = []
    bounds = np.flatnonzero(np.diff(np.r_[False, levels < -40, False].astype(int)))
    for i, j in bounds.reshape(-1, 2):
        if j - i >= 25 and i and j < len(levels):
            quiet.append([int(i * 10), int(j * 10)])
    result = []
    padded = np.pad(a, (192, 1216))
    windows = np.lib.stride_tricks.sliding_window_view(padded, 1024)[::640][
        : int(np.ceil(len(a) / 640))
    ]
    lags = np.arange(40, 247)
    for first in range(0, len(windows), 256):
        frames = windows[first : first + 256].astype(float)
        frames -= frames.mean(axis=1, keepdims=True)
        ac = np.fft.irfft(abs(np.fft.rfft(frames, 2048)) ** 2)[:, :247]
        en = np.pad(np.cumsum(frames**2, axis=1), ((0, 0), (1, 0)))
        norm = np.sqrt(en[:, 1024 - lags] * np.maximum(0, en[:, -1:] - en[:, lags]))
        corr = ac[:, lags] / np.maximum(1e-10, norm)
        for i, row in enumerate(corr):
            j = first + i
            z = levels[j * 4 : j * 4 + 4]
            db = (
                round(float(10 * np.log10(np.mean(10 ** (z / 10)))), 1)
                if len(z)
                else -100
            )
            peaks = np.where((row[1:-1] > row[:-2]) & (row[1:-1] >= row[2:]))[0] + 1
            hz = None
            if db >= -40 and len(peaks):
                best = max(0.60, 0.90 * row[peaks].max())
                usable = peaks[row[peaks] >= best]
                if len(usable):
                    k = usable[0]
                    a1, b, c = row[k - 1 : k + 2]
                    frac = 0.5 * (a1 - c) / (a1 - 2 * b + c)
                    hz = round(float(SAMPLE_RATE / (lags[k] + frac)), 1)
            result.append([hz, db])
    return result, quiet


def landmarks(face, width, height):
    """Distância labial relativa à distância entre cantos externos dos olhos."""
    points = np.array(
        [(face[k].x * width, face[k].y * height) for k in (33, 263, 61, 291, 13, 14)]
    )
    left, right = sorted(points[:2], key=lambda p: p[0])
    axis = right - left
    span = np.linalg.norm(axis)
    if span < 25 or not np.isfinite(points).all() or abs(axis[1]) > 0.85 * span:
        return None
    tilt = round(float(np.degrees(np.arctan2(axis[1], axis[0]))), 1)
    gap = round(float(100 * np.linalg.norm(points[4] - points[5]) / span), 1)
    coords = np.rint(points / [width, height] * 10000).astype(int)
    if coords.min() < 0 or coords.max() > 10000:
        return None
    return [tilt, gap, *coords.flatten().tolist()]


def adjacent_repeat(previous, current):
    """Check neighboring ASR turns. No assumption about speaker identity."""
    if not previous or previous.get("uncertain") or current.get("uncertain"):
        return None
    a, b = previous["words"], current["words"]
    if not 2 <= len(a) <= 12 or len(a) != len(b):
        return None
    # Allow a breath between two complete, longer clauses.
    limit = 1500 if len(a) >= 5 else 800
    if not 0 <= b[0]["start_ms"] - a[-1]["end_ms"] <= limit:
        return None
    if any(w["origin"] not in ("Whisper", "WhisperX") for w in a + b):
        return None

    def tokens(words):
        return [re.sub(r"[^\w]", "", w["text"].casefold()) for w in words]

    key = tokens(a)
    if not all(key) or key != tokens(b):
        return None
    return dict(
        kind="repeat",
        at=a[0]["start_ms"],
        end=b[-1]["end_ms"],
        label="Repeated phrase",
        value="2×",
        detail="“" + " ".join(key) + "” occurs in adjacent turns. Verify the speakers.",
    )


def repetitions(turns):
    events = []
    for turn in turns:
        if turn.get("uncertain"):
            continue
        words = turn["words"]
        tokens = [re.sub(r"[^\wÀ-ÿ]", "", x["text"].casefold()) for x in words]
        i = 0
        while i < len(words):
            # Prefer the shortest repeating unit, including a full repeated clause.
            for n in range(1, min(12, (len(words) - i) // 2) + 1):
                part = tokens[i : i + n]
                if not all(part) or len(part) != n:
                    continue
                j = i + n
                while tokens[j : j + n] == part and all(
                    0 <= words[k]["start_ms"] - words[k - 1]["end_ms"] <= 800
                    for k in range(j, j + n)
                ):
                    j += n
                if any(
                    not 0 <= words[k]["start_ms"] - words[k - 1]["end_ms"] <= 800
                    for k in range(i + 1, i + n)
                ):
                    continue
                if j == i + n or any(
                    w["origin"] not in ("WhisperX", "Whisper") for w in words[i:j]
                ):
                    continue
                events.append(
                    dict(
                        kind="repeat",
                        at=words[i]["start_ms"],
                        end=words[j - 1]["end_ms"],
                        label="Repetition",
                        value=f"{(j - i) // n}×",
                        detail="“"
                        + " ".join(part)
                        + "” repeats in the transcript. Check the audio.",
                    )
                )
                i = j
                break
            else:
                i += 1
    for prev, current in zip(turns, turns[1:]):
        hit = adjacent_repeat(prev, current)
        if hit:
            events.append(hit)
    return sorted(events, key=lambda e: e["at"])


def summarize(data, samples, quiet):
    n = len(samples)
    owner = [None] * n
    for t in data["turns"]:
        for i in range(
            max(0, (t["start_ms"] + 19) // 40), min(n, (t["end_ms"] + 19) // 40)
        ):
            owner[i] = t["voice"] if owner[i] is None else "?"
    by_voice = defaultdict(list)
    for i, (hz, _) in enumerate(samples):
        if hz and owner[i] not in (None, "?"):
            by_voice[owner[i]].append(hz)
    medians = {
        k: round(float(np.median(values)), 1)
        for k, values in by_voice.items()
        if len(values) >= 50
    }
    candidates = repetitions(data["turns"])
    for a, b in sorted(quiet, key=lambda q: q[0] - q[1])[:12]:
        candidates.append(
            dict(
                kind="quiet",
                at=a,
                end=b,
                label="Low audio",
                value=f"{b - a} ms",
                detail="Audio fell below −40 dBFS. Check for pauses, edits or microphone changes.",
            )
        )
    best = {}

    def rank(kind, strength, ms, label, value, detail):
        if kind not in best or strength > best[kind][0]:
            best[kind] = (
                strength,
                dict(
                    kind=kind,
                    at=ms,
                    end=ms + 40,
                    label=label,
                    value=value,
                    detail=detail,
                ),
            )

    for i in range(2, n - 2):
        v = owner[i]
        ref = medians.get(v)
        local = [x[0] for x in samples[i - 2 : i + 3]]
        if (
            ref
            and all(x == v for x in owner[i - 2 : i + 3])
            and all(local)
            and max(local) / min(local) < 1.25
        ):
            hz = round(float(np.median(local)))
            delta = (hz / ref - 1) * 100
            if delta >= 15:
                ref_label = str(ref)
                rank(
                    "pitch",
                    delta,
                    i * 40,
                    "Pitch increase",
                    f"+{delta:.0f}%",
                    f"200 ms median of {hz} Hz. Voice {v} baseline of {ref_label} Hz. Instantaneous pitch can vary.",
                )
    trace = data["trace"]
    for i in range(1, len(trace) - 1):
        seq = [r[3] if len(r) > 3 else None for r in trace[i - 1 : i + 2]]
        if not all(seq):
            continue
        angle = float(np.median([r[0] for r in seq]))
        gap = float(np.median([r[1] for r in seq]))
        if abs(angle) >= 5:
            rank(
                "tilt",
                abs(angle),
                i * 40,
                "Eye-line tilt",
                f"{angle:+.1f}°",
                "Eye-line angle in the image. The camera can also be tilted.",
            )
        if gap >= 4:
            rank(
                "lips",
                gap,
                i * 40,
                "Lip gap",
                f"{gap:.1f}%",
                "Lip separation divided by the distance between the outer eye corners.",
            )
    selected = []
    for event in (
        sorted(candidates, key=lambda e: e["kind"] != "repeat")[:1]
        + [r[1] for r in best.values()]
        + candidates
    ):
        if len(selected) >= 5:
            break
        if any(
            abs(e["at"] - event["at"]) < (1100 if e["kind"] == event["kind"] else 400)
            for e in selected
        ):
            continue
        selected.append(event)
    return dict(
        step_ms=STEP,
        samples=samples,
        quiet=quiet,
        medians=medians,
        events=sorted(selected, key=lambda r: r["at"]),
    )


def enrich(data, audio):
    samples, quiet = acoustic(audio)
    data["scope"] = summarize(data, samples, quiet)
    data["version"] = 13
    return data
