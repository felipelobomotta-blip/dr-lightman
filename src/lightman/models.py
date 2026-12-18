from dataclasses import dataclass, field
from typing import List


@dataclass
class BodySignals:
    detected: bool = False
    shoulder_elevation: float = 0.0  # elevação relativa ao baseline
    shoulder_asymmetry: float = 0.0  # encolhimento unilateral
    head_tilt_deg: float = 0.0
    self_touch_face: bool = False
    self_touch_neck: bool = False
    kinetic_energy: float = 0.0  # agitação corporal (0..1)
    posture_rigidity: float = 0.0  # congelamento motor (0..1)
    landmarks_2d: List[tuple[int, int]] = field(default_factory=list)
