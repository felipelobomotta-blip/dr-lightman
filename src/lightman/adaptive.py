"""Adaptive late fusion for offline, labelled research tasks only."""
import math
from dataclasses import dataclass

import numpy as np


def unit(value):
    if (
        isinstance(value, (bool, np.bool_))
        or not isinstance(value, (float, int, np.integer, np.floating))
        or not 0 <= value <= 1
    ):
        raise ValueError("Expected a finite score between zero and one")
    return float(value)


def sigmoid(x):
    return 1 / (1 + math.exp(-max(-40.0, min(40.0, x))))


@dataclass(frozen=True)
class AdaptiveFusion:
    # Log odds of routing to the external model. Quality represents the
    # availability of audiovisual signals, not the speaker's credibility.
    coefficients: tuple[float, float, float, float]

    def __post_init__(self):
        if len(self.coefficients) != 4 or not all(
            math.isfinite(x) for x in self.coefficients
        ):
            raise ValueError("Invalid gate")

    @staticmethod
    def features(local, external, quality):
        return (
            1.0,
            abs(2 * unit(external) - 1),
            abs(2 * unit(local) - 1),
            unit(quality) - 0.5,
        )

    def combine(self, local, external, quality):
        x = self.features(local, external, quality)
        w = sigmoid(sum(a * b for a, b in zip(x, self.coefficients)))
        return (1 - w) * local + w * external, w

    @classmethod
    def fit(cls, local, external, quality, labels):
        """Fit to out-of-source local predictions and blinded external scores."""
        if not (len(local) == len(external) == len(quality) == len(labels)) or set(
            labels
        ) != {0, 1}:
            raise ValueError("Complete calibration rows with both outcomes required")
        x = np.asarray([cls.features(*r) for r in zip(local, external, quality)])
        y = np.asarray(labels, dtype=float)
        a, b = np.asarray(local, float), np.asarray(external, float)
        if y.ndim != 1:
            raise ValueError("Expected binary labels")
        # Conservative prior. Trust the more decisive arm a little more,
        # and lean away from media-based inference on degraded input.
        prior = np.array([0.0, 1.0, -1.0, 0.5])
        beta = prior.copy()
        for _ in range(600):
            w = 1 / (1 + np.exp(-np.clip(x @ beta, -40, 40)))
            error = (1 - w) * a + w * b - y
            grad = x.T @ (2 * error * (b - a) * w * (1 - w)) + 0.05 * (beta - prior)
            beta -= 0.7 * grad / np.sqrt(len(y))
        return cls(tuple(map(float, beta)))
