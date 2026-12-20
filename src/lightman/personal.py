"""Per-turn, source-local measurements. No biometric identification or verdicts."""
import math

import numpy as np

from .scope import acoustic


def voice_sample(audio):
    """Describe a single time interval of 16 kHz mono float audio."""
    if len(audio) < 8000 or not np.isfinite(audio).all():
        return None
    samples, _ = acoustic(audio)
    voiced = [hz for hz, db in samples if hz and db >= -40]
    if len(voiced) < 8 or len(voiced) / len(samples) < 0.25:
        return None
    low, med, high = np.percentile(voiced, [20, 50, 80])
    return {
        "pitch": round(float(med), 1),
        "range_st": round(12 * math.log2(high / low), 2),
        "voiced": round(len(voiced) / len(samples), 3),
        "quiet": round(sum(db < -40 for _, db in samples) / len(samples), 3),
    }


def movement(before, after):
    """Semitone pitch shifts are comparable across different vocal registers."""
    if not before or not after:
        return None
    return [
        12 * math.log2(after["pitch"] / before["pitch"]),
        after["range_st"] - before["range_st"],
        after["voiced"] - before["voiced"],
        after["quiet"] - before["quiet"],
    ]


def fuse_pair(astra, local, cap):
    """Only allow a substantial update when the reader is uncertain."""
    for x in (astra, local, cap):
        if (
            isinstance(x, (bool, np.bool_))
            or not isinstance(x, (float, int, np.integer, np.floating))
            or not 0 <= x <= 1
        ):
            raise ValueError("Invalid score or cap")
    weight = cap * (1 - abs(2 * astra - 1))
    return astra + weight * (local - astra)
