"""
HOVIRA Deterministic Gesture Recognition Engine & FSM V2
Priority resolution state machine preventing gesture collisions and unintended OS actions.
"""
from enum import IntEnum
from dataclasses import dataclass
from typing import Optional, Tuple, Dict, Any
import numpy as np

from .biomechanics import Biomechanics, LandmarkIndex
from .finger_classifier import FingerClassificationResult, FingerClassifier, FingerState
from .air_tap import AirTapDetector


class GestureID(IntEnum):
    G_NONE = 0
    G_CURSOR_MOVE = 1
    G_CURSOR_STOP = 2
    G_CLICK_LEFT = 3
    G_DOUBLE_CLICK = 4
    G_CLICK_RIGHT = 5
    G_SCROLL_V = 6
    G_SCROLL_FAST = 7
    G_DRAG_DROP = 8
    G_PAUSE_TOGGLE = 9


@dataclass
class GestureEvent:
    gesture_id: GestureID
    action_type: str  # "MOVE", "STOP", "CLICK", "DOUBLE_CLICK", "RIGHT_CLICK", "SCROLL", "SCROLL_FAST", "DRAG_START", "DRAG_MOVE", "DRAG_END", "PAUSE", "PINCH_LATCH", "TAP_LATCH"
    payload: Dict[str, Any]
    timestamp_us: int


class GestureFSM:
    """
    Deterministic Finite State Machine resolving conflicting gestures by priority.
    Manages air-tap recognition, click debouncing, pinch duration latching, and scroll velocity.
    """

    PINCH_ENGAGE_THRESHOLD = 0.22      # Normalized pinch distance to engage (natural reach)
    PINCH_RELEASE_THRESHOLD = 0.30     # Normalized pinch distance to release
    CLICK_MAX_DURATION_MS = 200.0      # Pinch < 200ms is a single click
    DRAG_MIN_DURATION_MS = 200.0       # Pinch > 200ms becomes a drag (or instant on displacement)
    DOUBLE_CLICK_WINDOW_MS = 340.0     # Two clicks within 340ms triggers double click
    PAUSE_HOLD_DURATION_MS = 1000.0    # Open palm held > 1000ms toggles pause
    RIGHT_CLICK_COOLDOWN_MS = 350.0    # Cooldown between successive right clicks

    def __init__(self):
        self._is_paused = False
        self._pinch_start_time_us: Optional[int] = None
        self._last_left_click_time_us: Optional[int] = None
        self._last_right_click_time_us: Optional[int] = None
        self._is_dragging = False
        self._open_palm_start_us: Optional[int] = None
        self._pinch_anchor_coord: Optional[np.ndarray] = None
        self.air_tap_detector = AirTapDetector()

    def reset(self) -> None:
        self._is_paused = False
        self._pinch_start_time_us = None
        self._last_left_click_time_us = None
        self._last_right_click_time_us = None
        self._is_dragging = False
        self._open_palm_start_us = None
        self._pinch_anchor_coord = None
        self.air_tap_detector.reset()

    @property
    def is_paused(self) -> bool:
        return self._is_paused

    @property
    def is_dragging(self) -> bool:
        return self._is_dragging

    def evaluate(self, landmarks: np.ndarray, finger_result: FingerClassificationResult, timestamp_us: int) -> GestureEvent:
        """
        Evaluates landmarks and finger states, outputting a single deterministic GestureEvent.
        Strict priority order guarantees zero gesture overlap.
        """
        # Priority 1: Clenched Fist -> Emergency Hard Stop (instantaneous override)
        if finger_result.is_fist:
            self._pinch_start_time_us = None
            self._open_palm_start_us = None
            self.air_tap_detector.reset()
            if self._is_dragging:
                self._is_dragging = False
                return GestureEvent(GestureID.G_DRAG_DROP, "DRAG_END", {}, timestamp_us)
            return GestureEvent(GestureID.G_CURSOR_STOP, "STOP", {"reason": "fist"}, timestamp_us)

        # Priority 2: Open Palm Pause / Resume Toggle
        if finger_result.is_open_palm:
            self._pinch_start_time_us = None
            self.air_tap_detector.reset()
            if self._is_dragging:
                self._is_dragging = False
                return GestureEvent(GestureID.G_DRAG_DROP, "DRAG_END", {}, timestamp_us)

            if self._open_palm_start_us is None:
                self._open_palm_start_us = timestamp_us
            elif (timestamp_us - self._open_palm_start_us) / 1000.0 >= self.PAUSE_HOLD_DURATION_MS:
                self._is_paused = not self._is_paused
                self._open_palm_start_us = None
                return GestureEvent(GestureID.G_PAUSE_TOGGLE, "PAUSE", {"paused": self._is_paused}, timestamp_us)

            return GestureEvent(GestureID.G_CURSOR_STOP, "STOP", {"reason": "open_palm_hold"}, timestamp_us)
        else:
            self._open_palm_start_us = None

        if self._is_paused:
            return GestureEvent(GestureID.G_CURSOR_STOP, "STOP", {"reason": "paused"}, timestamp_us)

        # Priority 3: Three-Finger Fast Scroll (Index + Middle + Ring extended, Pinky folded)
        if finger_result.is_three_fingers:
            self._pinch_start_time_us = None
            self.air_tap_detector.reset()
            if self._is_dragging:
                self._is_dragging = False
                return GestureEvent(GestureID.G_DRAG_DROP, "DRAG_END", {}, timestamp_us)

            return GestureEvent(GestureID.G_SCROLL_FAST, "SCROLL_FAST", {
                "index_tip": landmarks[LandmarkIndex.INDEX_TIP].copy(),
                "middle_tip": landmarks[LandmarkIndex.MIDDLE_TIP].copy(),
                "ring_tip": landmarks[LandmarkIndex.RING_TIP].copy(),
            }, timestamp_us)

        # Priority 4: Two-Finger Normal Scroll (Index + Middle extended, others folded)
        if finger_result.is_index_and_middle:
            self._pinch_start_time_us = None
            self.air_tap_detector.reset()
            if self._is_dragging:
                self._is_dragging = False
                return GestureEvent(GestureID.G_DRAG_DROP, "DRAG_END", {}, timestamp_us)

            return GestureEvent(GestureID.G_SCROLL_V, "SCROLL", {
                "index_tip": landmarks[LandmarkIndex.INDEX_TIP].copy(),
                "middle_tip": landmarks[LandmarkIndex.MIDDLE_TIP].copy(),
            }, timestamp_us)

        # Priority 5: Index Finger Pointing Domain (G1, G2, G3, G6)
        if finger_result.is_index_only:
            # Measure scale-invariant distances
            thumb_index_dist = Biomechanics.compute_normalized_pinch_distance(
                landmarks, LandmarkIndex.THUMB_TIP, LandmarkIndex.INDEX_TIP
            )

            # Discrimination: Right click ONLY possible if middle finger is NOT curled into palm
            # When pointing with middle finger in palm, curl is > 100 deg, so right click is STRICTLY LOCKED OUT!
            middle_curl = Biomechanics.compute_finger_curl(landmarks, 2)
            if middle_curl < 95.0:
                thumb_middle_dist = Biomechanics.compute_normalized_pinch_distance(
                    landmarks, LandmarkIndex.THUMB_TIP, LandmarkIndex.MIDDLE_TIP
                )
                if thumb_middle_dist < self.PINCH_ENGAGE_THRESHOLD:
                    now_ms = timestamp_us / 1000.0
                    if self._last_right_click_time_us is None or (now_ms - (self._last_right_click_time_us / 1000.0)) > self.RIGHT_CLICK_COOLDOWN_MS:
                        self._last_right_click_time_us = timestamp_us
                        self._pinch_start_time_us = None
                        self.air_tap_detector.reset()
                        return GestureEvent(GestureID.G_CLICK_RIGHT, "RIGHT_CLICK", {}, timestamp_us)

            # Evaluate Thumb-to-Index Pinch / Drag
            if thumb_index_dist < self.PINCH_ENGAGE_THRESHOLD:
                self.air_tap_detector.reset()
                if self._pinch_start_time_us is None:
                    self._pinch_start_time_us = timestamp_us
                    self._pinch_anchor_coord = landmarks[LandmarkIndex.INDEX_TIP].copy()

                elapsed_ms = (timestamp_us - self._pinch_start_time_us) / 1000.0
                disp = float(np.linalg.norm(landmarks[LandmarkIndex.INDEX_TIP] - self._pinch_anchor_coord)) if self._pinch_anchor_coord is not None else 0.0

                # Instant catch: If finger moves (>0.014 displacement) OR held > DRAG_MIN_DURATION_MS, enter DRAG_MOVE!
                if disp > 0.014 or elapsed_ms >= self.DRAG_MIN_DURATION_MS:
                    self._is_dragging = True
                    return GestureEvent(GestureID.G_DRAG_DROP, "DRAG_MOVE", {
                        "cursor_coord": landmarks[LandmarkIndex.INDEX_TIP].copy(),
                        "anchor_coord": self._pinch_anchor_coord
                    }, timestamp_us)
                else:
                    # Pinch latched while evaluating click vs drag; freeze cursor anchor
                    return GestureEvent(GestureID.G_CURSOR_STOP, "PINCH_LATCH", {
                        "anchor_coord": self._pinch_anchor_coord
                    }, timestamp_us)
            else:
                # Pinch is released
                if self._pinch_start_time_us is not None:
                    elapsed_ms = (timestamp_us - self._pinch_start_time_us) / 1000.0
                    self._pinch_start_time_us = None

                    if self._is_dragging:
                        self._is_dragging = False
                        return GestureEvent(GestureID.G_DRAG_DROP, "DRAG_END", {}, timestamp_us)

                    if elapsed_ms < self.CLICK_MAX_DURATION_MS:
                        if self._last_left_click_time_us is not None:
                            click_interval_ms = (timestamp_us - self._last_left_click_time_us) / 1000.0
                            if click_interval_ms < self.DOUBLE_CLICK_WINDOW_MS:
                                self._last_left_click_time_us = None
                                return GestureEvent(GestureID.G_DOUBLE_CLICK, "DOUBLE_CLICK", {}, timestamp_us)

                        self._last_left_click_time_us = timestamp_us
                        return GestureEvent(GestureID.G_CLICK_LEFT, "CLICK", {}, timestamp_us)

            # Evaluate Index Dynamic Air-Tap (G2)
            index_curl = Biomechanics.compute_finger_curl(landmarks, 1)
            in_prog, is_click, is_double = self.air_tap_detector.update(
                index_curl, timestamp_us, is_index_pointing=True
            )

            if is_double:
                return GestureEvent(GestureID.G_DOUBLE_CLICK, "DOUBLE_CLICK", {}, timestamp_us)
            if is_click:
                return GestureEvent(GestureID.G_CLICK_LEFT, "CLICK", {}, timestamp_us)
            if in_prog:
                # Down-stroke or return in progress: lock coordinates to prevent drift
                return GestureEvent(GestureID.G_CURSOR_STOP, "TAP_LATCH", {}, timestamp_us)

            # Standard Cursor Move (G1)
            return GestureEvent(GestureID.G_CURSOR_MOVE, "MOVE", {
                "cursor_coord": landmarks[LandmarkIndex.INDEX_TIP].copy(),
                "pip_coord": landmarks[LandmarkIndex.INDEX_PIP].copy()
            }, timestamp_us)

        # Fallback: Non-standard hand pose -> Stop cursor
        self.air_tap_detector.reset()
        if self._is_dragging:
            self._is_dragging = False
            return GestureEvent(GestureID.G_DRAG_DROP, "DRAG_END", {}, timestamp_us)

        self._pinch_start_time_us = None
        return GestureEvent(GestureID.G_CURSOR_STOP, "STOP", {"reason": "secondary_finger_raised"}, timestamp_us)
