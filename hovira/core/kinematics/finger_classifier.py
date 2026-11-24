"""
HOVIRA Biomechanical Finger State Classifier
Classifies 5-finger extension/flexion states with hysteresis and scale normalization.
"""
from enum import IntEnum
from dataclasses import dataclass
from typing import List, Tuple
import numpy as np
from .biomechanics import Biomechanics, LandmarkIndex


class FingerState(IntEnum):
    FOLDED = 0
    EXTENDED = 1
    AMBIGUOUS = 2


@dataclass(frozen=True)
class FingerClassificationResult:
    states: Tuple[FingerState, FingerState, FingerState, FingerState, FingerState]
    is_extended: Tuple[bool, bool, bool, bool, bool]
    flexion_angles: Tuple[float, float, float, float, float]
    palm_scale: float
    confidence: float
    curl_angles: Tuple[float, float, float, float, float] = (0.0, 0.0, 0.0, 0.0, 0.0)

    @property
    def is_index_only(self) -> bool:
        """Returns True if index finger is extended and non-thumb fingers (middle, ring, pinky) are folded."""
        return self.is_extended[1] and not (self.is_extended[2] or self.is_extended[3] or self.is_extended[4])

    @property
    def is_index_and_middle(self) -> bool:
        """Returns True if index and middle fingers are extended (scroll gesture)."""
        return self.is_extended[1] and self.is_extended[2] and not (self.is_extended[3] or self.is_extended[4])

    @property
    def is_three_fingers(self) -> bool:
        """Returns True if index, middle, and ring are extended, and pinky is folded (fast scroll gesture)."""
        return self.is_extended[1] and self.is_extended[2] and self.is_extended[3] and not self.is_extended[4]

    @property
    def is_fist(self) -> bool:
        """Returns True if all fingers are folded."""
        return not any(self.is_extended)

    @property
    def is_open_palm(self) -> bool:
        """Returns True if all 5 fingers are extended."""
        return all(self.is_extended)


class FingerClassifier:
    """
    Classifies 5 finger states using 3D joint-angle flexions and local coordinate heights.
    Applies temporal hysteresis to prevent flutter around boundary angles.
    """

    EXTENDED_ANGLE_THRESHOLD = 50.0   # Flexion < 50 deg -> EXTENDED
    FOLDED_ANGLE_THRESHOLD = 135.0    # Flexion > 135 deg -> FOLDED

    def __init__(self, history_len: int = 3):
        self.history_len = history_len
        self._prev_states: List[FingerState] = [FingerState.FOLDED] * 5

    def reset(self) -> None:
        self._prev_states = [FingerState.FOLDED] * 5

    def classify(self, landmarks: np.ndarray, is_left_hand: bool = False, tracking_confidence: float = 1.0) -> FingerClassificationResult:
        """
        Classifies hand landmarks into 5-finger states using 3D radial extension and curl angles.
        landmarks: np.ndarray of shape (21, 3).
        """
        palm_scale = Biomechanics.compute_palm_scale(landmarks)

        states: List[FingerState] = []
        is_extended_list: List[bool] = []
        flexions: List[float] = []

        tips = [LandmarkIndex.THUMB_TIP, LandmarkIndex.INDEX_TIP, LandmarkIndex.MIDDLE_TIP, LandmarkIndex.RING_TIP, LandmarkIndex.PINKY_TIP]
        mcps = [LandmarkIndex.THUMB_MCP, LandmarkIndex.INDEX_MCP, LandmarkIndex.MIDDLE_MCP, LandmarkIndex.RING_MCP, LandmarkIndex.PINKY_MCP]

        curls: List[float] = []

        for i in range(5):
            flex = Biomechanics.compute_finger_flexion(landmarks, i)
            flexions.append(flex)
            curl = Biomechanics.compute_finger_curl(landmarks, i)
            curls.append(curl)

            # Primary classification: 3D radial extension and joint curl
            if i == 0:  # Thumb
                thumb_dist = float(np.linalg.norm(landmarks[LandmarkIndex.THUMB_TIP] - landmarks[LandmarkIndex.INDEX_MCP])) / palm_scale
                if thumb_dist > 0.58 and flex < 50.0:
                    new_state = FingerState.EXTENDED
                elif thumb_dist < 0.44 or flex > 85.0:
                    new_state = FingerState.FOLDED
                else:
                    new_state = self._prev_states[0]
            else:
                base = 1 + i * 4
                tip = base + 3
                pip = base + 1
                dip = base + 2
                d_tip_wrist = float(np.linalg.norm(landmarks[tip] - landmarks[LandmarkIndex.WRIST]))
                d_pip_wrist = float(np.linalg.norm(landmarks[pip] - landmarks[LandmarkIndex.WRIST]))

                a_pip = Biomechanics.calculate_angle_3d(landmarks[base], landmarks[pip], landmarks[dip])
                a_dip = Biomechanics.calculate_angle_3d(landmarks[pip], landmarks[dip], landmarks[tip])
                curl = (180.0 - a_pip) + (180.0 - a_dip)

                if d_tip_wrist > d_pip_wrist * 1.06 and curl < 75.0:
                    new_state = FingerState.EXTENDED
                elif d_tip_wrist < d_pip_wrist * 0.98 or curl > 120.0:
                    new_state = FingerState.FOLDED
                else:
                    new_state = self._prev_states[i]  # Hysteresis

            states.append(new_state)
            is_extended_list.append(new_state == FingerState.EXTENDED)
            self._prev_states[i] = new_state

        return FingerClassificationResult(
            states=(states[0], states[1], states[2], states[3], states[4]),
            is_extended=(is_extended_list[0], is_extended_list[1], is_extended_list[2], is_extended_list[3], is_extended_list[4]),
            flexion_angles=(flexions[0], flexions[1], flexions[2], flexions[3], flexions[4]),
            palm_scale=palm_scale,
            confidence=tracking_confidence,
            curl_angles=(curls[0], curls[1], curls[2], curls[3], curls[4])
        )
