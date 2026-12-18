"""Sinal audiovisual experimental por quadro. Sem rastreamento de identidade."""

from pathlib import Path
import numpy as np

MODELS = Path(__file__).resolve().parents[2] / "models"


def centered_crop(frame, landmarks):
    import cv2

    h, w = frame.shape[:2]
    points = np.array([(p.x * w, p.y * h) for p in landmarks])
    low, high = points.min(0), points.max(0)
    x, y = (low + high) / 2
    s = max(high - low) / 2
    if s < 26 or min(low) < 0 or high[0] >= w or high[1] >= h:
        return None, None
    # Região central do recorte de 224 px usado no exemplo do TalkNet.
    crop = frame[
        int(y - 0.3 * s) : min(h, int(y + 1.1 * s)),
        max(0, int(x - 0.7 * s)) : int(x + 0.7 * s),
    ]
    gray = cv2.cvtColor(crop, cv2.COLOR_RGB2GRAY)
    return cv2.resize(gray, (112, 112)), (x, y, s)
