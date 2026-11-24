"""
Unit tests for HOVIRA Win32 DirectInput Mouse Controller (Phase 2)
"""
import pytest
import sys
from hovira.desktop.input.win32_mouse import Win32MouseController


def test_mouse_controller_mock_mode():
    controller = Win32MouseController(enable_mock=True)
    assert not controller.is_windows

    # Test relative movement
    controller.move_relative(15, -10)
    pos = controller.get_cursor_position()
    assert pos == (515, 490)

    # Test clicks
    controller.click_left()
    controller.click_right()
    controller.double_click()

    assert len(controller.mock_history) >= 4


def test_mouse_controller_live_api():
    """Tests live Win32 API functions on Windows host."""
    if sys.platform != "win32":
        pytest.skip("Win32 tests only run on Windows")

    controller = Win32MouseController(enable_mock=False)
    assert controller.is_windows

    # Get cursor position should return valid screen coordinates
    x, y = controller.get_cursor_position()
    assert isinstance(x, int)
    assert isinstance(y, int)
    assert x >= 0
    assert y >= 0

    # Ensure release_all executes safely without error
    controller.release_all()
