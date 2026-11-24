"""
Unit tests for HOVIRA Finger State Classifier (Phase 1)
"""
import pytest
import numpy as np
from hovira.core.kinematics.biomechanics import LandmarkIndex
from hovira.core.kinematics.finger_classifier import FingerClassifier, FingerState


@pytest.fixture
def index_only_hand():
    """Generates hand with strictly index extended, all others curled."""
    lm = np.zeros((21, 3), dtype=np.float32)
    lm[LandmarkIndex.WRIST] = [0.0, 0.0, 0.0]

    # Thumb curled
    lm[LandmarkIndex.THUMB_CMC] = [-0.04, 0.04, 0.0]
    lm[LandmarkIndex.THUMB_MCP] = [-0.06, 0.06, 0.0]
    lm[LandmarkIndex.THUMB_IP] = [-0.05, 0.08, -0.02]
    lm[LandmarkIndex.THUMB_TIP] = [-0.03, 0.09, -0.02]

    # Index (straight extended)
    lm[LandmarkIndex.INDEX_MCP] = [-0.04, 0.12, 0.0]
    lm[LandmarkIndex.INDEX_PIP] = [-0.04, 0.18, 0.0]
    lm[LandmarkIndex.INDEX_DIP] = [-0.04, 0.23, 0.0]
    lm[LandmarkIndex.INDEX_TIP] = [-0.04, 0.28, 0.0]

    # Middle (folded)
    lm[LandmarkIndex.MIDDLE_MCP] = [0.0, 0.13, 0.0]
    lm[LandmarkIndex.MIDDLE_PIP] = [0.0, 0.16, -0.04]
    lm[LandmarkIndex.MIDDLE_DIP] = [0.0, 0.12, -0.06]
    lm[LandmarkIndex.MIDDLE_TIP] = [0.0, 0.08, -0.04]

    # Ring (folded)
    lm[LandmarkIndex.RING_MCP] = [0.04, 0.12, 0.0]
    lm[LandmarkIndex.RING_PIP] = [0.04, 0.15, -0.04]
    lm[LandmarkIndex.RING_DIP] = [0.04, 0.11, -0.06]
    lm[LandmarkIndex.RING_TIP] = [0.04, 0.07, -0.04]

    # Pinky (folded)
    lm[LandmarkIndex.PINKY_MCP] = [0.07, 0.10, 0.0]
    lm[LandmarkIndex.PINKY_PIP] = [0.07, 0.13, -0.04]
    lm[LandmarkIndex.PINKY_DIP] = [0.07, 0.09, -0.06]
    lm[LandmarkIndex.PINKY_TIP] = [0.07, 0.06, -0.04]

    return lm


def test_index_only_classification(index_only_hand):
    classifier = FingerClassifier()
    result = classifier.classify(index_only_hand)

    assert result.is_index_only is True
    assert result.is_extended[1] is True   # Index extended
    assert result.is_extended[2] is False  # Middle folded
    assert result.is_extended[3] is False  # Ring folded
    assert result.is_extended[4] is False  # Pinky folded


def test_hysteresis_preserves_state(index_only_hand):
    classifier = FingerClassifier()
    # First classify as index only
    res1 = classifier.classify(index_only_hand)
    assert res1.is_index_only is True

    # Slightly bend index into boundary angle
    ambiguous_hand = index_only_hand.copy()
    ambiguous_hand[LandmarkIndex.INDEX_TIP] = [-0.04, 0.22, -0.05]
    res2 = classifier.classify(ambiguous_hand)

    # Should remain extended due to hysteresis
    assert res2.is_extended[1] is True
