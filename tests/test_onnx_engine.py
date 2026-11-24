"""
Unit tests for HOVIRA ONNX Vision Engine (Phase 6)
"""
import pytest
import numpy as np
from hovira.desktop.vision.onnx_engine import OnnxVisionEngine


def test_onnx_vision_engine_initialization_and_inference():
    engine = OnnxVisionEngine(model_path=None)
    assert engine.is_ready is True

    # Test synthetic BGR image: 480x640x3
    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)
    tensor = engine.preprocess(dummy_frame)
    assert tensor.shape == (1, 3, 224, 224)
    assert tensor.dtype == np.float32

    landmarks, conf = engine.infer(dummy_frame)
    assert landmarks is not None
    assert landmarks.shape == (21, 3)
    assert conf > 0.5
