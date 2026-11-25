"""
Comprehensive verification suite for HOVIRA Gesture Engine V2.
Validates conflict rejection, dynamic air-tap, right-click discrimination, 2F/3F scroll, and drag latching.
"""
import pytest
import numpy as np

from hovira.core.kinematics.biomechanics import LandmarkIndex, Biomechanics
from hovira.core.kinematics.finger_classifier import (
    FingerClassifier,
    FingerClassificationResult,
    FingerState,
)
from hovira.core.kinematics.gesture_fsm import GestureFSM, GestureID, GestureEvent


def _create_mock_hand_landmarks(
    index_curl: float = 15.0,
    middle_curl: float = 140.0,
    ring_curl: float = 140.0,
    pinky_curl: float = 140.0,
    thumb_index_dist: float = 0.50,
    thumb_middle_dist: float = 0.50
) -> np.ndarray:
    """Creates a mock 21-landmark array conforming to specified curl angles and distances."""
    lm = np.zeros((21, 3), dtype=np.float32)
    # Wrist at (0.5, 0.8, 0.0)
    lm[LandmarkIndex.WRIST] = [0.5, 0.8, 0.0]
    # Middle MCP at (0.5, 0.5, 0.0) -> palm scale = 0.3
    lm[LandmarkIndex.MIDDLE_MCP] = [0.5, 0.5, 0.0]
    lm[LandmarkIndex.INDEX_MCP] = [0.42, 0.52, 0.0]
    lm[LandmarkIndex.RING_MCP] = [0.58, 0.52, 0.0]
    lm[LandmarkIndex.PINKY_MCP] = [0.65, 0.55, 0.0]

    # Index finger
    lm[LandmarkIndex.INDEX_PIP] = [0.42, 0.40, 0.0]
    lm[LandmarkIndex.INDEX_DIP] = [0.42, 0.30, 0.0]
    lm[LandmarkIndex.INDEX_TIP] = [0.42, 0.20, 0.0]

    # Thumb
    lm[LandmarkIndex.THUMB_CMC] = [0.35, 0.70, 0.0]
    lm[LandmarkIndex.THUMB_MCP] = [0.30, 0.60, 0.0]
    lm[LandmarkIndex.THUMB_IP] = [0.28, 0.50, 0.0]
    lm[LandmarkIndex.THUMB_TIP] = [0.28, 0.40, 0.0]

    # Middle finger
    lm[LandmarkIndex.MIDDLE_PIP] = [0.50, 0.40, 0.0]
    lm[LandmarkIndex.MIDDLE_DIP] = [0.50, 0.30, 0.0]
    lm[LandmarkIndex.MIDDLE_TIP] = [0.50, 0.20, 0.0]

    # Ring finger
    lm[LandmarkIndex.RING_PIP] = [0.58, 0.42, 0.0]
    lm[LandmarkIndex.RING_DIP] = [0.58, 0.32, 0.0]
    lm[LandmarkIndex.RING_TIP] = [0.58, 0.22, 0.0]

    # Pinky finger
    lm[LandmarkIndex.PINKY_PIP] = [0.65, 0.45, 0.0]
    lm[LandmarkIndex.PINKY_DIP] = [0.65, 0.35, 0.0]
    lm[LandmarkIndex.PINKY_TIP] = [0.65, 0.25, 0.0]

    # If folded, pull tip close to MCP/wrist
    if middle_curl > 100.0:
        lm[LandmarkIndex.MIDDLE_TIP] = [0.50, 0.52, 0.0]
        lm[LandmarkIndex.MIDDLE_DIP] = [0.50, 0.46, -0.05]
    if ring_curl > 100.0:
        lm[LandmarkIndex.RING_TIP] = [0.58, 0.53, 0.0]
        lm[LandmarkIndex.RING_DIP] = [0.58, 0.47, -0.05]
    if pinky_curl > 100.0:
        lm[LandmarkIndex.PINKY_TIP] = [0.65, 0.55, 0.0]
        lm[LandmarkIndex.PINKY_DIP] = [0.65, 0.49, -0.05]

    # Set thumb tip relative to index or middle tip
    palm_scale = 0.3
    if thumb_index_dist <= 0.25:
        lm[LandmarkIndex.THUMB_TIP] = lm[LandmarkIndex.INDEX_TIP] + np.array([thumb_index_dist * palm_scale, 0.0, 0.0], dtype=np.float32)

    return lm


def test_v2_pointing_rejects_false_right_click_when_middle_curled():
    """CRITICAL: Normal pointing with middle curled into fist MUST NEVER trigger right click."""
    fsm = GestureFSM()
    t_us = 1_000_000

    # Middle finger is curled in palm (curl > 100 deg)
    # Even if thumb tip is physically close to middle fingertip, right-click must be rejected!
    lm = _create_mock_hand_landmarks(middle_curl=135.0)
    # Force thumb tip close to curled middle tip to test anti-collision rejection
    lm[LandmarkIndex.THUMB_TIP] = lm[LandmarkIndex.MIDDLE_TIP] + np.array([0.02, 0.01, 0.0], dtype=np.float32)

    f_res = FingerClassificationResult(
        states=(FingerState.FOLDED, FingerState.EXTENDED, FingerState.FOLDED, FingerState.FOLDED, FingerState.FOLDED),
        is_extended=(False, True, False, False, False),
        flexion_angles=(30.0, 10.0, 140.0, 140.0, 140.0),
        palm_scale=0.3,
        confidence=1.0,
        curl_angles=(30.0, 12.0, 135.0, 135.0, 135.0)
    )

    event = fsm.evaluate(lm, f_res, t_us)
    # Must NOT be RIGHT_CLICK! Must be normal MOVE!
    assert event.action_type != "RIGHT_CLICK"
    assert event.action_type == "MOVE"
    assert event.gesture_id == GestureID.G_CURSOR_MOVE


def test_v2_dynamic_air_tap_triggers_left_click():
    """Verifies that dynamic index air-tap triggers single left click with coordinate latching."""
    fsm = GestureFSM()
    t_us = 1_000_000

    lm = _create_mock_hand_landmarks(index_curl=15.0)
    f_res = FingerClassificationResult(
        states=(FingerState.FOLDED, FingerState.EXTENDED, FingerState.FOLDED, FingerState.FOLDED, FingerState.FOLDED),
        is_extended=(False, True, False, False, False),
        flexion_angles=(30.0, 15.0, 140.0, 140.0, 140.0),
        palm_scale=0.3,
        confidence=1.0,
        curl_angles=(30.0, 15.0, 135.0, 135.0, 135.0)
    )

    # 1. Steady pointing
    for _ in range(5):
        event = fsm.evaluate(lm, f_res, t_us)
        assert event.action_type == "MOVE"
        t_us += 16_667

    # 2. Down-stroke: deflect index tip downwards (~34 deg curl)
    lm_flex = lm.copy()
    lm_flex[LandmarkIndex.INDEX_TIP] = [0.42, 0.24, -0.09]
    lm_flex[LandmarkIndex.INDEX_DIP] = [0.42, 0.315, -0.04]
    event = fsm.evaluate(lm_flex, f_res, t_us)
    assert event.action_type in ["TAP_LATCH", "MOVE"]
    t_us += 50_000

    # 3. Rebound back to baseline (elapsed ~50ms >= MIN_TAP_DURATION_MS)
    event = fsm.evaluate(lm, f_res, t_us)
    # Click emitted!
    assert event.action_type == "CLICK"
    assert event.gesture_id == GestureID.G_CLICK_LEFT


def test_v2_three_finger_fast_scroll():
    """Verifies that 3 fingers extended triggers G_SCROLL_FAST."""
    fsm = GestureFSM()
    t_us = 1_000_000

    lm = _create_mock_hand_landmarks(middle_curl=20.0, ring_curl=20.0, pinky_curl=140.0)
    f_res = FingerClassificationResult(
        states=(FingerState.FOLDED, FingerState.EXTENDED, FingerState.EXTENDED, FingerState.EXTENDED, FingerState.FOLDED),
        is_extended=(False, True, True, True, False),
        flexion_angles=(30.0, 10.0, 12.0, 14.0, 140.0),
        palm_scale=0.3,
        confidence=1.0,
        curl_angles=(30.0, 10.0, 12.0, 14.0, 140.0)
    )

    event = fsm.evaluate(lm, f_res, t_us)
    assert event.gesture_id == GestureID.G_SCROLL_FAST
    assert event.action_type == "SCROLL_FAST"
    assert "ring_tip" in event.payload


def test_v2_drag_latch_and_release():
    """Verifies that sustained pinch (>280ms) enters DRAG_MOVE and releases cleanly."""
    fsm = GestureFSM()
    t_us = 1_000_000

    # Hand with thumb and index pinched
    lm = _create_mock_hand_landmarks(thumb_index_dist=0.12)
    f_res = FingerClassificationResult(
        states=(FingerState.FOLDED, FingerState.EXTENDED, FingerState.FOLDED, FingerState.FOLDED, FingerState.FOLDED),
        is_extended=(False, True, False, False, False),
        flexion_angles=(30.0, 15.0, 140.0, 140.0, 140.0),
        palm_scale=0.3,
        confidence=1.0,
        curl_angles=(30.0, 15.0, 135.0, 135.0, 135.0)
    )

    # Frame 1: Pinch start -> PINCH_LATCH (coordinates frozen)
    event1 = fsm.evaluate(lm, f_res, t_us)
    assert event1.action_type == "PINCH_LATCH"

    # Frame 2: 150ms later (still within click/latch window)
    t_us += 150_000
    event2 = fsm.evaluate(lm, f_res, t_us)
    assert event2.action_type == "PINCH_LATCH"

    # Frame 3: 300ms elapsed -> DRAG_MOVE engaged!
    t_us += 150_000
    event3 = fsm.evaluate(lm, f_res, t_us)
    assert event3.action_type == "DRAG_MOVE"
    assert fsm.is_dragging


def test_v2_instant_drag_catch_on_movement():
    """Verifies that pinch + immediate movement triggers DRAG_MOVE without timer wait."""
    fsm = GestureFSM()
    t_us = 1_000_000

    lm = _create_mock_hand_landmarks(thumb_index_dist=0.12)
    f_res = FingerClassificationResult(
        states=(FingerState.FOLDED, FingerState.EXTENDED, FingerState.FOLDED, FingerState.FOLDED, FingerState.FOLDED),
        is_extended=(False, True, False, False, False),
        flexion_angles=(30.0, 15.0, 140.0, 140.0, 140.0),
        palm_scale=0.3,
        confidence=1.0,
        curl_angles=(30.0, 15.0, 135.0, 135.0, 135.0)
    )

    # Initial pinch frame: latched
    ev1 = fsm.evaluate(lm, f_res, t_us)
    assert ev1.action_type == "PINCH_LATCH"

    # Next frame only 30ms later (well below 200ms timer), but finger has moved by 0.03
    lm_moved = lm.copy()
    lm_moved[LandmarkIndex.INDEX_TIP] = lm[LandmarkIndex.INDEX_TIP] + np.array([0.03, 0.03, 0.0], dtype=np.float32)
    t_us += 30_000

    ev2 = fsm.evaluate(lm_moved, f_res, t_us)
    # Instant catch triggers DRAG_MOVE immediately!
    assert ev2.action_type == "DRAG_MOVE"
    assert ev2.gesture_id == GestureID.G_DRAG_DROP

    # Frame 4: Release pinch
    t_us += 50_000
    lm_released = _create_mock_hand_landmarks(thumb_index_dist=0.60)
    event4 = fsm.evaluate(lm_released, f_res, t_us)
    assert event4.action_type == "DRAG_END"
    assert not fsm.is_dragging


def test_v2_emergency_stop_overrides_drag():
    """Verifies that forming a fist immediately terminates an active drag."""
    fsm = GestureFSM()
    t_us = 1_000_000

    # Start drag
    lm_pinch = _create_mock_hand_landmarks(thumb_index_dist=0.12)
    f_res_point = FingerClassificationResult(
        states=(FingerState.FOLDED, FingerState.EXTENDED, FingerState.FOLDED, FingerState.FOLDED, FingerState.FOLDED),
        is_extended=(False, True, False, False, False),
        flexion_angles=(30.0, 15.0, 140.0, 140.0, 140.0),
        palm_scale=0.3,
        confidence=1.0,
        curl_angles=(30.0, 15.0, 135.0, 135.0, 135.0)
    )
    fsm.evaluate(lm_pinch, f_res_point, t_us)
    t_us += 300_000
    fsm.evaluate(lm_pinch, f_res_point, t_us)
    assert fsm.is_dragging

    # Sudden clenched fist
    f_res_fist = FingerClassificationResult(
        states=(FingerState.FOLDED, FingerState.FOLDED, FingerState.FOLDED, FingerState.FOLDED, FingerState.FOLDED),
        is_extended=(False, False, False, False, False),
        flexion_angles=(120.0, 140.0, 140.0, 140.0, 140.0),
        palm_scale=0.3,
        confidence=1.0,
        curl_angles=(120.0, 140.0, 140.0, 140.0, 140.0)
    )
    event = fsm.evaluate(lm_pinch, f_res_fist, t_us + 16_667)
    # Must immediately end drag and release mouse!
    assert event.action_type == "DRAG_END"
    assert not fsm.is_dragging
