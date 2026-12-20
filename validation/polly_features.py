"""Compute speaker-relative changes from exactly the media in the blind packets."""
import hashlib
import json
import sys
import wave
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from lightman.personal import movement, voice_sample
from lightman.scope import landmarks


def changes(samples):
    return [
        v for sample in samples[1:] if (v := movement(samples[0], sample)) is not None
    ]


def visual(tiles, detect):
    rows = []
    for chunk in np.split(tiles, 4):
        positions = []
        for tile in np.hsplit(chunk, 3):
            faces = detect(cv2.cvtColor(tile, cv2.COLOR_BGR2RGB))
            if len(faces) == 1:
                values = landmarks(faces[0], tile.shape[1], tile.shape[0])
                if values and all(np.isfinite(values[:2])):
                    positions.append(values[:2])
        rows.append(np.median(positions, axis=0) if len(positions) >= 2 else None)
    if rows[0] is None:
        return []
    return [list(abs(v - rows[0])) for v in rows[1:] if v is not None]


def describe(stem, detect):
    raw = [stem.with_suffix(ext).read_bytes() for ext in (".jpg", ".wav", ".txt")]
    with wave.open(str(stem.with_suffix(".wav"))) as f:
        if (f.getnchannels(), f.getsampwidth(), f.getframerate(), f.getnframes()) != (
            1,
            2,
            16000,
            128000,
        ):
            raise ValueError("Wrong sample format")
        x = np.frombuffer(f.readframes(128000), dtype="<i2") / 32768
    samples = [voice_sample(row) for row in np.split(x, 4)]
    image = cv2.imdecode(np.frombuffer(raw[0], np.uint8), cv2.IMREAD_COLOR)
    if image.shape != (648, 864, 3):
        raise ValueError("Wrong contact sheet")
    return {
        "audio": changes(samples),
        "face": visual(image, detect),
        "digest": hashlib.sha256(b"".join(raw)).hexdigest(),
    }


def extract(root):
    import mediapipe as mp

    opts = mp.tasks.vision.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(
            model_asset_path=str(ROOT / "models/face_landmarker.task")
        ),
        num_faces=3,
        running_mode=mp.tasks.vision.RunningMode.IMAGE,
    )
    with mp.tasks.vision.FaceLandmarker.create_from_options(opts) as detector:

        def detect(tile):
            return detector.detect(
                mp.Image(image_format=mp.ImageFormat.SRGB, data=tile)
            ).face_landmarks

        for folder, count in (("development", 40), ("evaluation", 96)):
            rows = {
                p.stem: describe(p.with_suffix(""), detect)
                for p in sorted((root / folder).glob("*.jpg"))
            }
            if len(rows) != count:
                raise ValueError("Wrong packet count")
            (root / (folder + ".features")).write_text(
                json.dumps(rows, sort_keys=True), encoding="utf8"
            )
            print(
                folder,
                [sum(len(v[k]) >= 2 for v in rows.values()) for k in ("audio", "face")],
                flush=True,
            )


if __name__ == "__main__":
    extract(Path(sys.argv[1]))
