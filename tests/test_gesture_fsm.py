"""
Unit tests for HOVIRA Gesture Recognition FSM (Phase 1)
"""
import pytest
import numpy as np
from hovira.core.kinematics.biomechanics import LandmarkIndex
from hovira.core.kinematics.finger_classifier import FingerClassificationResult, FingerState
from hovira.core.kinematics.gesture_fsm import GestureFSM, GestureID


@pytest.fixture
def base_landmarks():
    lm = np.zeros((21, 3), dtype=np.float32)
    lm[LandmarkIndex.WRIST] = [0.0, 0.0, 0.0]
    lm[LandmarkIndex.MIDDLE_MCP] = [0.0, 0.12, 0.0]
    lm[LandmarkIndex.INDEX_TIP] = [-0.04, 0.25, 0.0]
    lm[LandmarkIndex.THUMB_TIP] = [-0.10, 0.15, 0.0]
    return lm


def test_cursor_move_gesture(base_landmarks):
    fsm = GestureFSM()
    # Finger result: strictly index only extended
    f_res = FingerClassificationResult(
        states=(FingerState.FOLDED, FingerState.EXTENDED, FingerState.FOLDED, FingerState.FOLDED, FingerState.FOLDED),
        is_extended=(False, True, False, False, False),
        flexion_angles=(100.0, 10.0, 160.0, 160.0, 160.0),
        palm_scale=0.12,
        confidence=0.95
    )

    event = fsm.evaluate(base_landmarks, f_res, timestamp_us=1000000)
    assert event.gesture_id == GestureID.G_CURSOR_MOVE
    assert event.action_type == "MOVE"


def test_secondary_finger_stops_cursor(base_landmarks):
    fsm = GestureFSM()
    # Middle finger also extended
    f_res = FingerClassificationResult(
        states=(FingerState.FOLDED, FingerState.EXTENDED, FingerState.EXTENDED, FingerState.FOLDED, FingerState.FOLDED),
        is_extended=(False, True, True, False, False),
        flexion_angles=(100.0, 10.0, 15.0, 160.0, 160.0),
        palm_scale=0.12,
        confidence=0.95
    )

    event = fsm.evaluate(base_landmarks, f_res, timestamp_us=1000000)
    # Index + Middle -> SCROLL gesture
    assert event.gesture_id == GestureID.G_SCROLL_V
    assert event.action_type == "SCROLL"


def test_pinch_click_lifecycle(base_landmarks):
    fsm = GestureFSM()
    f_res = FingerClassificationResult(
        states=(FingerState.FOLDED, FingerState.EXTENDED, FingerState.FOLDED, FingerState.FOLDED, FingerState.FOLDED),
        is_extended=(False, True, False, False, False),
        flexion_angles=(100.0, 10.0, 160.0, 160.0, 160.0),
        palm_scale=0.12,
        confidence=0.95
    )

    # 1. Normal move
    ev1 = fsm.evaluate(base_landmarks, f_res, timestamp_us=1000000)
    assert ev1.gesture_id == GestureID.G_CURSOR_MOVE

    # 2. Pinch engaged: bring Thumb and Index tips together
    pinched = base_landmarks.copy()
    pinched[LandmarkIndex.THUMB_TIP] = [-0.04, 0.24, 0.0]  # Very close to Index Tip
    ev2 = fsm.evaluate(pinched, f_res, timestamp_us=1033000)
    assert ev2.action_type == "PINCH_LATCH"

    # 3. Pinch released 100ms later (normal click duration)
    ev3 = fsm.evaluate(base_landmarks, f_res, timestamp_us=1133000)
    assert ev3.gesture_id == GestureID.G_CLICK_LEFT
    assert ev3.action_type == "CLICK"


def test_double_click_cadence(base_landmarks):
    fsm = GestureFSM()
    f_res = FingerClassificationResult(
        states=(FingerState.FOLDED, FingerState.EXTENDED, FingerState.FOLDED, FingerState.FOLDED, FingerState.FOLDED),
        is_extended=(False, True, False, False, False),
        flexion_angles=(100.0, 10.0, 160.0, 160.0, 160.0),
        palm_scale=0.12,
        confidence=0.95
    )

    pinched = base_landmarks.copy()
    pinched[LandmarkIndex.THUMB_TIP] = [-0.04, 0.24, 0.0]

    # Click 1
    fsm.evaluate(pinched, f_res, timestamp_us=1000000)
    ev1 = fsm.evaluate(base_landmarks, f_res, timestamp_us=1080000)
    assert ev1.gesture_id == GestureID.G_CLICK_LEFT

    # Click 2 within 180ms
    fsm.evaluate(pinched, f_res, timestamp_us=1160000)
    ev2 = fsm.evaluate(base_landmarks, f_res, timestamp_us=1240000)
    assert ev2.gesture_id == GestureID.G_DOUBLE_CLICK
    assert ev2.action_type == "DOUBLE_CLICK"
