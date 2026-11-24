"""
Unit tests for HOVIRA Biomechanics Model (Phase 1)
"""
import pytest
import numpy as np
from hovira.core.kinematics.biomechanics import Biomechanics, LandmarkIndex


@pytest.fixture
def flat_hand_landmarks():
    """Generates synthetic landmarks for a flat open hand facing camera."""
    lm = np.zeros((21, 3), dtype=np.float32)
    # Wrist at origin
    lm[LandmarkIndex.WRIST] = [0.0, 0.0, 0.0]
    
    # Thumb (curving out)
    lm[LandmarkIndex.THUMB_CMC] = [-0.05, 0.05, 0.0]
    lm[LandmarkIndex.THUMB_MCP] = [-0.09, 0.10, 0.0]
    lm[LandmarkIndex.THUMB_IP] = [-0.12, 0.15, 0.0]
    lm[LandmarkIndex.THUMB_TIP] = [-0.14, 0.20, 0.0]

    # Index (straight up)
    lm[LandmarkIndex.INDEX_MCP] = [-0.04, 0.12, 0.0]
    lm[LandmarkIndex.INDEX_PIP] = [-0.04, 0.18, 0.0]
    lm[LandmarkIndex.INDEX_DIP] = [-0.04, 0.23, 0.0]
    lm[LandmarkIndex.INDEX_TIP] = [-0.04, 0.27, 0.0]

    # Middle (straight up)
    lm[LandmarkIndex.MIDDLE_MCP] = [0.0, 0.13, 0.0]
    lm[LandmarkIndex.MIDDLE_PIP] = [0.0, 0.20, 0.0]
    lm[LandmarkIndex.MIDDLE_DIP] = [0.0, 0.25, 0.0]
    lm[LandmarkIndex.MIDDLE_TIP] = [0.0, 0.30, 0.0]

    # Ring (straight up)
    lm[LandmarkIndex.RING_MCP] = [0.04, 0.12, 0.0]
    lm[LandmarkIndex.RING_PIP] = [0.04, 0.18, 0.0]
    lm[LandmarkIndex.RING_DIP] = [0.04, 0.23, 0.0]
    lm[LandmarkIndex.RING_TIP] = [0.04, 0.27, 0.0]

    # Pinky (straight up)
    lm[LandmarkIndex.PINKY_MCP] = [0.07, 0.10, 0.0]
    lm[LandmarkIndex.PINKY_PIP] = [0.07, 0.15, 0.0]
    lm[LandmarkIndex.PINKY_DIP] = [0.07, 0.19, 0.0]
    lm[LandmarkIndex.PINKY_TIP] = [0.07, 0.23, 0.0]

    return lm


def test_palm_scale_calculation(flat_hand_landmarks):
    scale = Biomechanics.compute_palm_scale(flat_hand_landmarks)
    assert scale > 0.0
    assert abs(scale - 0.13) < 0.01


def test_local_basis_construction(flat_hand_landmarks):
    u, v, w, scale = Biomechanics.compute_local_basis(flat_hand_landmarks)
    # Check orthonormality
    assert abs(np.dot(u, v)) < 1e-4
    assert abs(np.dot(v, w)) < 1e-4
    assert abs(np.dot(u, w)) < 1e-4
    assert abs(np.linalg.norm(u) - 1.0) < 1e-4
    assert abs(np.linalg.norm(v) - 1.0) < 1e-4
    assert abs(np.linalg.norm(w) - 1.0) < 1e-4


def test_finger_flexion_straight_finger(flat_hand_landmarks):
    # Straight index finger should have low flexion (< 25 deg accounting for wrist-to-MCP lateral offset)
    flex_index = Biomechanics.compute_finger_flexion(flat_hand_landmarks, 1)
    assert flex_index < 25.0


def test_finger_flexion_curled_finger(flat_hand_landmarks):
    # Curl middle finger down into palm
    curled = flat_hand_landmarks.copy()
    curled[LandmarkIndex.MIDDLE_PIP] = [0.0, 0.15, -0.05]
    curled[LandmarkIndex.MIDDLE_DIP] = [0.0, 0.12, -0.07]
    curled[LandmarkIndex.MIDDLE_TIP] = [0.0, 0.08, -0.05]

    flex_middle = Biomechanics.compute_finger_flexion(curled, 2)
    assert flex_middle > 120.0


def test_normalized_pinch_distance(flat_hand_landmarks):
    d = Biomechanics.compute_normalized_pinch_distance(
        flat_hand_landmarks, LandmarkIndex.THUMB_TIP, LandmarkIndex.INDEX_TIP
    )
    assert d > 0.5  # Unpinched
