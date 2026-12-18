"""Medições visuais do modo local. Não persiste imagens ou vetores."""

import numpy as np
from collections import deque
from .active_voice import centered_crop, MODELS
from .scope import landmarks


class Vision:
    def __enter__(self):
        import mediapipe as mp
        from .body_analyzer import BodyAnalyzer

        self.mp = mp
        v = mp.tasks.vision
        self.detector = v.FaceLandmarker.create_from_options(
            v.FaceLandmarkerOptions(
                base_options=mp.tasks.BaseOptions(
                    model_asset_path=str(MODELS / "face_landmarker.task")
                ),
                running_mode=v.RunningMode.VIDEO,
                num_faces=2,
                output_face_blendshapes=True,
            )
        )
        self.body = (
            BodyAnalyzer(MODELS / "pose_landmarker_lite.task")
            if (MODELS / "pose_landmarker_lite.task").exists()
            else None
        )
        self.last = -1
        self.last_pose = -400
        self.shoulders = None
        self.buf = deque(maxlen=60)
        self.box = None
        self.batch = []
        return self

    def __exit__(self, *args):
        self.detector.close()
        if self.body:
            self.body.close()

    def inspect(self, bgr, t):
        import cv2

        mp = self.mp
        rgb = np.ascontiguousarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
        h, w = rgb.shape[:2]
        self.last = max(t, self.last + 1)
        result = self.detector.detect_for_video(
            mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), self.last
        )
        count = len(result.face_landmarks)
        out = dict(
            face=None,
            faces=count,
            jaw=None,
            pose=None,
            blink=None,
            brow=None,
            smile=None,
        )
        if count != 1:
            self.buf.clear()
            self.box = self.shoulders = None
            return out
        face = result.face_landmarks[0]
        crop, box = centered_crop(rgb, face)
        marks = landmarks(face, w, h) if box else None
        if not marks:
            self.buf.clear()
            self.box = None
            return out
        if self.box and (
            np.hypot(box[0] - self.box[0], box[1] - self.box[1]) > 0.6 * self.box[2]
            or not 0.65 < box[2] / self.box[2] < 1.5
        ):
            self.buf.clear()
            out["changed"] = True
        self.box = box
        self.buf.append((t, crop))
        if t - self.buf[0][0] >= 1480:
            self.batch = list(self.buf)
            self.buf.clear()
            out["batch"] = True
        cats = {c.category_name: c.score for c in result.face_blendshapes[0]}

        def avg(name):
            return round(
                (cats.get(name + "Left", 0) + cats.get(name + "Right", 0)) / 2, 3
            )

        if self.body and t - self.last_pose >= 300:
            pose = self.body.process(bgr, t)
            self.last_pose = t
            self.shoulders = None
            if pose.detected:
                a, b = pose.landmarks_2d[11:13]
                if min(a[1], b[1]) >= 0 and max(a[1], b[1]) < h:
                    self.shoulders = [
                        round(a[0] / w, 3),
                        round(a[1] / h, 3),
                        round(b[0] / w, 3),
                        round(b[1] / h, 3),
                    ]
        out.update(
            face=marks,
            jaw=round(cats.get("jawOpen", 0), 3),
            blink=avg("eyeBlink"),
            brow=round(cats.get("browInnerUp", 0), 3),
            smile=avg("mouthSmile"),
            pose=self.shoulders,
        )
        return out


class ActiveVoice:
    def __init__(self):
        import torch
        from safetensors.torch import load_file
        from .talknet.talkNetModel import talkNetModel

        torch.set_num_threads(2)
        self.weights = load_file(str(MODELS / "talknet.safetensors"))
        self.net = talkNetModel()
        self.net.load_state_dict(
            {k[6:]: v for k, v in self.weights.items() if k.startswith("model.")}
        )
        self.net.eval()

    def predict(self, frames, samples):
        from python_speech_features import mfcc
        import torch

        n = len(frames)
        if np.mean(samples**2) < 1e-5:
            return None
        feats = mfcc(
            np.clip(samples * 32767, -32768, 32767).astype(np.int16), 16000, numcep=13
        )
        feats = np.pad(feats, ((0, max(0, 4 * n - len(feats))), (0, 0)))[: 4 * n]
        with torch.inference_mode():
            a = self.net.forward_audio_frontend(
                torch.from_numpy(feats).float().unsqueeze(0)
            )
            v = self.net.forward_visual_frontend(
                torch.from_numpy(np.stack(frames)).float().unsqueeze(0)
            )
            combined = self.net.forward_audio_visual_backend(
                *self.net.forward_cross_attention(a, v)
            )
            raw = torch.nn.functional.linear(
                combined,
                self.weights["lossAV.FC.weight"],
                self.weights["lossAV.FC.bias"],
            )[:, 1]
            return round(float(raw.median()), 3) if torch.isfinite(raw).all() else None
