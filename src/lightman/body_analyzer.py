"""Analisador corporal (linguagem corporal, ombros, auto-toque e energia cinética)
baseado em MediaPipe PoseLandmarker."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Optional

import cv2
import mediapipe as mp
import numpy as np

from .models import BodySignals

# Índices dos landmarks do MediaPipe Pose
NOSE = 0
LEFT_EAR = 7
RIGHT_EAR = 8
LEFT_SHOULDER = 11
RIGHT_SHOULDER = 12
LEFT_WRIST = 15
RIGHT_WRIST = 16
LEFT_INDEX = 19
RIGHT_INDEX = 20


class BodyAnalyzer:
    """Detecta sinais posturais: encolhimento de ombros, auto-toque e rigidez."""

    def __init__(self, model_path: Path) -> None:
        base_options = mp.tasks.BaseOptions(model_asset_path=str(model_path))
        options = mp.tasks.vision.PoseLandmarkerOptions(
            base_options=base_options,
            running_mode=mp.tasks.vision.RunningMode.VIDEO,
            num_poses=1,
            min_pose_detection_confidence=0.5,
            min_pose_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self._landmarker = mp.tasks.vision.PoseLandmarker.create_from_options(options)
        self._last_timestamp_ms = -1
        self._baseline_neck_ratio: Optional[float] = None
        self._prev_points: Optional[np.ndarray] = None
        self._energy_ema: float = 0.0

    def close(self) -> None:
        self._landmarker.close()

    def process(self, frame_bgr: np.ndarray, timestamp_ms: int) -> BodySignals:
        if timestamp_ms <= self._last_timestamp_ms:
            timestamp_ms = self._last_timestamp_ms + 1
        self._last_timestamp_ms = timestamp_ms

        h, w = frame_bgr.shape[:2]
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        result = self._landmarker.detect_for_video(mp_image, timestamp_ms)

        signals = BodySignals()
        if not result.pose_landmarks:
            return signals

        lms = result.pose_landmarks[0]
        signals.detected = True
        signals.landmarks_2d = [(int(lm.x * w), int(lm.y * h)) for lm in lms]

        ls = lms[LEFT_SHOULDER]
        rs = lms[RIGHT_SHOULDER]
        nose = lms[NOSE]
        le = lms[LEFT_EAR]
        re = lms[RIGHT_EAR]

        shoulder_width = max(1e-4, math.hypot(ls.x - rs.x, ls.y - rs.y))
        shoulder_mid_x = 0.5 * (ls.x + rs.x)
        shoulder_mid_y = 0.5 * (ls.y + rs.y)

        # 1. Encolhimento de ombros (distância vertical normalizada entre nariz e linha dos ombros)
        neck_ratio = (shoulder_mid_y - nose.y) / shoulder_width
        if self._baseline_neck_ratio is None:
            self._baseline_neck_ratio = neck_ratio
        else:
            # Adaptação bem lenta do baseline postural
            self._baseline_neck_ratio = (
                0.99 * self._baseline_neck_ratio + 0.01 * neck_ratio
            )

        # Se neck_ratio diminui, os ombros subiram (encolhimento)
        elevation = max(
            0.0,
            (self._baseline_neck_ratio - neck_ratio)
            / max(0.15, self._baseline_neck_ratio),
        )
        signals.shoulder_elevation = float(np.clip(elevation * 2.5, 0.0, 1.0))

        # 2. Assimetria dos ombros (encolhimento unilateral — clássico sinal de dúvida/hesitação)
        asymmetry = abs(ls.y - rs.y) / shoulder_width
        signals.shoulder_asymmetry = float(np.clip(asymmetry * 3.0, 0.0, 1.0))

        # 3. Inclinação lateral da cabeça (head tilt)
        signals.head_tilt_deg = math.degrees(math.atan2(le.y - re.y, le.x - re.x))

        # 4. Gestos auto-apaziguadores (mãos próximas ao rosto ou pescoço)
        neck_x, neck_y = shoulder_mid_x, 0.5 * (nose.y + shoulder_mid_y)
        hands = [lms[LEFT_WRIST], lms[RIGHT_WRIST], lms[LEFT_INDEX], lms[RIGHT_INDEX]]
        for hand in hands:
            if getattr(hand, "visibility", 1.0) < 0.45:
                continue
            dist_face = math.hypot(hand.x - nose.x, hand.y - nose.y) / shoulder_width
            dist_neck = math.hypot(hand.x - neck_x, hand.y - neck_y) / shoulder_width
            if dist_face < 0.45:
                signals.self_touch_face = True
            if dist_neck < 0.42:
                signals.self_touch_neck = True

        # 5. Energia cinética (agitação vs congelamento motor)
        key_indices = (NOSE, LEFT_SHOULDER, RIGHT_SHOULDER, LEFT_WRIST, RIGHT_WRIST)
        curr_pts = np.array(
            [[lms[i].x, lms[i].y] for i in key_indices], dtype=np.float32
        )
        if self._prev_points is not None:
            disp = (
                float(np.mean(np.linalg.norm(curr_pts - self._prev_points, axis=1)))
                / shoulder_width
            )
            norm_energy = float(np.clip(disp * 12.0, 0.0, 1.0))
            self._energy_ema = 0.8 * self._energy_ema + 0.2 * norm_energy
        self._prev_points = curr_pts

        signals.kinetic_energy = float(np.clip(self._energy_ema, 0.0, 1.0))
        signals.posture_rigidity = float(
            np.clip(1.0 - (self._energy_ema * 4.0), 0.0, 1.0)
        )

        return signals
