"""Restrict the local contribution when the two models disagree."""
from lightman.adaptive import AdaptiveFusion, unit


def guarded(gate: AdaptiveFusion, local: float, astra: float, quality: float):
    """Return the combined research score and the local weight.

    Stronger external confidence leaves less room for a local correction.
    Only scores in [0, 1] from a calibrated task-specific pipeline are valid.
    """
    local, astra, quality = map(unit, (local, astra, quality))
    _, external_share = gate.combine(local, astra, quality)
    confidence = abs(2 * astra - 1)
    local_cap = 0.40 * (1 - confidence)
    if (local >= 0.5) != (astra >= 0.5):
        local_cap *= 0.5 + 0.5 * abs(2 * local - 1)
    weight = min(local_cap, 1 - external_share)
    return astra + weight * (local - astra), weight
