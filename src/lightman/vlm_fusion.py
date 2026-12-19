"""Offline study only. The live app never infers intent or truthfulness.

Use two matched views and a logistic head fitted on other catalogue groups.
Raw answer token probabilities are not interchangeable with its output.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from dataclasses import dataclass

VLM_AXES: Tuple[Tuple[str, str], ...] = (
    (
        "p_deceptive",
        "Overall, is this courtroom testimony more likely:\nA = TRUTHFUL\nB = DECEPTIVE\nAnswer with a single letter (A or B) only.",
    ),
    (
        "p_incongruent",
        "Comparing facial expression and verbal content, is the witness's demeanor:\nA = EMOTIONALLY CONGRUENT AND NATURAL\nB = INCONGRUENT, FORCED, OR MASKED\nAnswer with a single letter (A or B) only.",
    ),
    (
        "p_evasive",
        "Evaluating the transcript (CBCA / Reality Monitoring), is the statement:\nA = SPECIFIC, DIRECT, AND RICH IN SPONTANEOUS DETAILS\nB = EVASIVE, HEDGED, DISTANCING, OR REHEARSED\nAnswer with a single letter (A or B) only.",
    ),
    (
        "p_tension",
        "Evaluating facial tension, gaze stability, and vocal/verbal hesitation, is the witness showing:\nA = LOW COGNITIVE LOAD AND RELAXED DELIVERY\nB = HIGH COGNITIVE LOAD, TENSION, OR STRESS CUES\nAnswer with a single letter (A or B) only.",
    ),
)

SYS_PROMPT = (
    "You are an objective forensic behavioral analyst evaluating real courtroom testimony clips. "
    "Evaluate facial cues, gaze, affect-speech congruence, verbal specificity (Reality Monitoring / CBCA), "
    "and cognitive load. Be strictly calibrated between A and B."
)


def prob_to_logodds(p: float, eps: float = 1e-5) -> float:
    if not 0 < eps < 0.5 or not math.isfinite(float(p)) or not 0 <= p <= 1:
        raise ValueError("Invalid probability or clipping parameter")
    clamped = min(1.0 - eps, max(eps, float(p)))
    return math.log(clamped / (1.0 - clamped))


def logodds_to_prob(z: float) -> float:
    if not math.isfinite(float(z)):
        raise ValueError("Invalid log odds")
    z = max(-25.0, min(25.0, float(z)))
    return 1.0 / (1.0 + math.exp(-z))


def build_biometric_dossier(session: Dict[str, Any]) -> str:
    """Formats Dr. Lightman's scope/studio session dictionary into a concise,
    leak-free quantitative dossier suitable for grounding a local VLM."""
    dur_s = float(session.get("duration", 0)) / 1000.0
    turns = session.get("turns") or []
    scope = session.get("scope") or {}
    events = scope.get("events") or []
    medians = scope.get("medians") or {}
    quiet = scope.get("quiet") or []
    pairs = session.get("pairs") or []

    pitch_str = (
        ", ".join(f"Voice {k}: {v} Hz" for k, v in sorted(medians.items()))
        if medians
        else "unavailable"
    )
    event_bits = [
        f"{e.get('label', e.get('kind', 'event'))} ({e.get('value', '')}) @{e.get('at', 0)/1000:.1f}s"
        for e in events[:6]
    ]
    events_str = "; ".join(event_bits) if event_bits else "none flagged"
    total_words = sum(len(str(t.get("text", "")).split()) for t in turns)
    wps = total_words / max(0.5, dur_s) if dur_s > 0 else 0.0

    return (
        f"Duration: {dur_s:.1f}s | Turns: {len(turns)} | Speech rate: {wps:.2f} words/s ({total_words} words)\n"
        f"VOCAL BASELINE (Dr. Lightman Scope): {pitch_str} | Low-audio pauses (>=250ms): {len(quiet)}\n"
        f"FLAGGED OBSERVABLE EVENTS: {events_str}\n"
        f"LITERAL STATEMENT DIVERGENCES (same voice): {len(pairs)}"
    )


AXIS_NAMES = tuple(name for name, _ in VLM_AXES)


def unit(value):
    if (
        isinstance(value, (bool, str))
        or not math.isfinite(float(value))
        or not 0 <= value <= 1
    ):
        raise ValueError("Expected a finite probability between 0 and 1")
    return float(value)


def view_features(uniform, guided):
    """Keep the feature order identical at training and scoring time."""
    for view in (uniform, guided):
        if not isinstance(view, dict) or set(view) != set(AXIS_NAMES):
            raise ValueError("Both complete four-axis views are required")
    return tuple(
        prob_to_logodds(unit(view[k])) for view in (uniform, guided) for k in AXIS_NAMES
    )


@dataclass(frozen=True)
class DualViewHead:
    """A standardized logistic regression fitted on training data only."""

    means: tuple[float, ...]
    scales: tuple[float, ...]
    weights: tuple[float, ...]
    intercept: float

    def __post_init__(self):
        if any(len(x) != 8 for x in (self.means, self.scales, self.weights)):
            raise ValueError("Expected eight coefficients per vector")
        if min(self.scales) <= 0 or not all(
            math.isfinite(x)
            for x in (*self.means, *self.scales, *self.weights, self.intercept)
        ):
            raise ValueError("Invalid regression coefficients")

    def score(self, uniform, guided):
        x = view_features(uniform, guided)
        z = self.intercept + math.fsum(
            (v - m) / s * w
            for v, m, s, w in zip(x, self.means, self.scales, self.weights)
        )
        return logodds_to_prob(z)


def fuse_with_abstention(
    lightman_prob, vlm_axes=None, *, guided=None, head=None, abstain_margin=0.08
):
    """Research endpoint. Never silently substitute a raw axis or one view."""
    lm = unit(lightman_prob)
    bound = unit(abstain_margin)
    if bound > 0.5:
        raise ValueError("Margin must be at most 0.5")
    if not isinstance(head, DualViewHead) or vlm_axes is None or guided is None:
        return dict(
            status="INSUFFICIENT_EVIDENCE",
            abstained=True,
            used_local_vlm=False,
            fused_index=None,
            lightman_index=lm,
            vlm_index=None,
            margin=None,
            guidance="Provide two complete views and a fitted research head.",
        )
    vlm = head.score(vlm_axes, guided)
    score = 0.72 * lm + 0.28 * vlm
    margin = abs(score - 0.5)
    abstain = margin < bound or score == 0.5
    return dict(
        status="INCONCLUSIVE_ABSTAIN" if abstain else "RESEARCH_SCORE",
        abstained=abstain,
        used_local_vlm=True,
        fused_index=score,
        lightman_index=lm,
        vlm_index=vlm,
        margin=margin,
        guidance="For aggregate study only. Verify statements from independent sources.",
    )


class LocalQwenVLM:
    """Optional 4-bit local Qwen3-VL runner (requires torch+CUDA, transformers, bitsandbytes)."""

    def __init__(self, model_path: str | Path) -> None:
        self.model_path = str(model_path)
        self._processor = None
        self._model = None
        self._id_a = 0
        self._id_b = 0

    def load(self) -> None:
        import torch
        from transformers import AutoModelForImageTextToText, AutoProcessor

        self._processor = AutoProcessor.from_pretrained(
            self.model_path, local_files_only=True
        )
        self._model = AutoModelForImageTextToText.from_pretrained(
            self.model_path,
            device_map="auto",
            local_files_only=True,
            dtype=torch.bfloat16,
            use_kernels=False,
        )
        self._model.eval()
        tok = self._processor.tokenizer
        self._id_a = tok.encode("A", add_special_tokens=False)[-1]
        self._id_b = tok.encode("B", add_special_tokens=False)[-1]

    def score_axes(
        self,
        grid_image_path: str | Path,
        transcript: str,
        dossier: Optional[str] = None,
    ) -> Dict[str, float]:
        import torch
        from PIL import Image

        if self._model is None or self._processor is None:
            self.load()
        img = (
            Image.open(grid_image_path)
            .convert("RGB")
            .resize((480, 320), Image.Resampling.LANCZOS)
        )
        tr = transcript.strip()[:750]
        if dossier:
            ctx = (
                "This 2x3 grid shows 6 face close-ups selected by Dr. Lightman's biometric engine at peak moments (Baseline, AU4 Brow, AU24 Lips, Asymmetry, Gaze Shift, Vocal Pitch).\n"
                f"Dr. Lightman Quantitative Telemetry:\n{dossier}\n\n"
                f'Transcript:\n"""{tr}"""'
            )
        else:
            ctx = f'This 2x3 grid shows 6 chronological frames from a real courtroom testimony.\nTranscript:\n"""{tr}"""'

        scores: Dict[str, float] = {}
        with torch.inference_mode():
            for key, question in VLM_AXES:
                messages = [
                    {
                        "role": "system",
                        "content": [{"type": "text", "text": SYS_PROMPT}],
                    },
                    {
                        "role": "user",
                        "content": [
                            {"type": "image", "image": img},
                            {"type": "text", "text": f"{ctx}\n\n{question}"},
                        ],
                    },
                ]
                prompt = self._processor.apply_chat_template(
                    messages, tokenize=False, add_generation_prompt=True
                )
                inputs = self._processor(
                    text=[prompt], images=[img], padding=True, return_tensors="pt"
                )
                inputs = {k: v.to(self._model.device) for k, v in inputs.items()}
                logits = self._model(**inputs).logits[0, -1, :]
                pair = torch.stack([logits[self._id_a], logits[self._id_b]]).float()
                scores[key] = round(float(torch.softmax(pair, dim=0)[1].item()), 5)
        return scores
