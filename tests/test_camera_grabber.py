"""
Unit tests for HOVIRA Camera Grabber (Phase 6)
"""
import pytest
from hovira.desktop.capture.camera_grabber import CameraGrabber


def test_camera_grabber_initialization_and_lifecycle():
    grabber = CameraGrabber(camera_index=999, target_fps=30)
    # Non-existent camera index 999 should return False gracefully without crashing
    assert grabber.start() is False

    frame, ts = grabber.get_latest_frame()
    assert frame is None
    assert ts == 0.0

    grabber.stop()
