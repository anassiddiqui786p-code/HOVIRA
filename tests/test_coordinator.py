"""
Unit tests for HOVIRA Master Coordinator (Phase 5 & End-to-End Mode B)
"""
import pytest
import time
import numpy as np
from hovira.core.kinematics.biomechanics import LandmarkIndex
from hovira.desktop.coordinator import HoviraCoordinator


@pytest.fixture
def mock_coordinator():
    coord = HoviraCoordinator(port=58999, enable_mock_mouse=True)
    return coord


def _make_index_only_landmarks():
    lm = np.zeros((21, 3), dtype=np.float32)
    lm[LandmarkIndex.WRIST] = [0.0, 0.0, 0.0]
    lm[LandmarkIndex.MIDDLE_MCP] = [0.0, 0.13, 0.0]

    # Index extended
    lm[LandmarkIndex.INDEX_MCP] = [-0.04, 0.12, 0.0]
    lm[LandmarkIndex.INDEX_PIP] = [-0.04, 0.18, 0.0]
    lm[LandmarkIndex.INDEX_DIP] = [-0.04, 0.23, 0.0]
    lm[LandmarkIndex.INDEX_TIP] = [-0.04, 0.28, 0.0]

    # Thumb curled on lateral side
    lm[LandmarkIndex.THUMB_CMC] = [-0.04, 0.04, 0.0]
    lm[LandmarkIndex.THUMB_MCP] = [-0.06, 0.06, 0.0]
    lm[LandmarkIndex.THUMB_IP] = [-0.08, 0.08, 0.0]
    lm[LandmarkIndex.THUMB_TIP] = [-0.08, 0.09, 0.0]

    # Other fingers curled into palm
    for tip in [LandmarkIndex.MIDDLE_TIP, LandmarkIndex.RING_TIP, LandmarkIndex.PINKY_TIP]:
        lm[tip] = [0.0, 0.06, -0.05]
    for pip in [LandmarkIndex.MIDDLE_PIP, LandmarkIndex.RING_PIP, LandmarkIndex.PINKY_PIP]:
        lm[pip] = [0.0, 0.08, -0.03]
    for mcp in [LandmarkIndex.RING_MCP, LandmarkIndex.PINKY_MCP]:
        lm[mcp] = [0.05, 0.10, 0.0]

    return lm


def test_coordinator_cursor_movement_pipeline(mock_coordinator):
    lm = _make_index_only_landmarks()

    # Frame 1
    mock_coordinator.process_frame(lm, timestamp_us=1000000)

    # Frame 2: Index tip moves to [-0.03, 0.30] after 35ms
    time.sleep(0.035)
    lm2 = lm.copy()
    lm2[LandmarkIndex.INDEX_TIP] = [-0.03, 0.30, 0.0]
    mock_coordinator.process_frame(lm2, timestamp_us=1035000)

    # Coordinator should have dispatched cursor movement to mock mouse
    assert len(mock_coordinator.mouse.mock_history) > 0
    assert mock_coordinator.mouse.mock_history[-1]["flags"] & mock_coordinator.mouse.MOUSEEVENTF_MOVE


def test_coordinator_pinch_click(mock_coordinator):
    lm = _make_index_only_landmarks()

    # Initial frame to establish state
    mock_coordinator.process_frame(lm, timestamp_us=1000000)

    # Pinch engaged: Thumb moves to touch Index tip
    lm_pinched = lm.copy()
    lm_pinched[LandmarkIndex.THUMB_TIP] = [-0.04, 0.27, 0.0]
    mock_coordinator.process_frame(lm_pinched, timestamp_us=1030000)

    # Pinch released 80ms later
    time.sleep(0.085)
    mock_coordinator.process_frame(lm, timestamp_us=1115000)

    # Mock mouse should have recorded left down and left up (click)
    left_events = [
        ev for ev in mock_coordinator.mouse.mock_history
        if ev["flags"] & (mock_coordinator.mouse.MOUSEEVENTF_LEFTDOWN | mock_coordinator.mouse.MOUSEEVENTF_LEFTUP)
    ]
    assert len(left_events) >= 2


def test_coordinator_drag_and_autoscroll(mock_coordinator):
    """Verifies that dragging in lower frame margin automatically triggers wheel scrolling."""
    lm = _make_index_only_landmarks()
    # Shift entire hand into lower camera zone (hand_y > 0.80)
    lm_lower = lm + np.array([0.0, 0.58, 0.0], dtype=np.float32)
    mock_coordinator.process_frame(lm_lower, timestamp_us=1000000)

    # Pinch engaged
    lm_pinched = lm_lower.copy()
    lm_pinched[LandmarkIndex.THUMB_TIP] = lm_pinched[LandmarkIndex.INDEX_TIP] + np.array([0.0, -0.01, 0.0], dtype=np.float32)

    mock_coordinator.process_frame(lm_pinched, timestamp_us=1050000)
    time.sleep(0.22)

    # Move slightly to engage instant drag and autoscroll in lower zone
    lm_pinched[LandmarkIndex.INDEX_TIP] += np.array([0.02, 0.02, 0.0], dtype=np.float32)
    lm_pinched[LandmarkIndex.THUMB_TIP] += np.array([0.02, 0.02, 0.0], dtype=np.float32)
    mock_coordinator.process_frame(lm_pinched, timestamp_us=1300000)

    # Wheel events should have been dispatched due to edge auto-scroll
    wheel_events = [
        ev for ev in mock_coordinator.mouse.mock_history
        if ev["flags"] & mock_coordinator.mouse.MOUSEEVENTF_WHEEL
    ]
    assert len(wheel_events) > 0
    # Negative delta = scroll down
    assert wheel_events[0]["data"] < 0
