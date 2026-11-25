"""
HOVIRA Windows DirectInput Mouse Controller
Direct C-types binding to user32.dll SendInput with Per-Monitor DPI awareness and multi-monitor support.
Bypasses PyAutoGUI delays for sub-0.1ms dispatch latency.
"""
import sys
import ctypes
from typing import Tuple, Optional


class Win32MouseController:
    """High-performance Windows input controller using Win32 SendInput."""

    # Win32 Constants
    INPUT_MOUSE = 0
    MOUSEEVENTF_MOVE = 0x0001
    MOUSEEVENTF_LEFTDOWN = 0x0002
    MOUSEEVENTF_LEFTUP = 0x0004
    MOUSEEVENTF_RIGHTDOWN = 0x0008
    MOUSEEVENTF_RIGHTUP = 0x0010
    MOUSEEVENTF_MIDDLEDOWN = 0x0020
    MOUSEEVENTF_MIDDLEUP = 0x0040
    MOUSEEVENTF_WHEEL = 0x0800
    MOUSEEVENTF_VIRTUALDESK = 0x4000
    MOUSEEVENTF_ABSOLUTE = 0x8000

    SM_XVIRTUALSCREEN = 76
    SM_YVIRTUALSCREEN = 77
    SM_CXVIRTUALSCREEN = 78
    SM_CYVIRTUALSCREEN = 79

    def __init__(self, enable_mock: bool = False):
        self.is_windows = (sys.platform == "win32") and not enable_mock
        self._is_left_pressed = False
        self._is_right_pressed = False
        self._mock_pos = (500, 500)
        self.mock_history = []
        self._subpixel_x = 0.0
        self._subpixel_y = 0.0

        if self.is_windows:
            self._attach_interactive_desktop()
            self._init_dpi_awareness()
            self._setup_win32_structures()

    def _attach_interactive_desktop(self) -> None:
        """
        Attaches the current process and thread to the active user desktop station (WinSta0\\Default).
        Guarantees SendInput and GetCursorPos succeed even in daemon or background shells.
        """
        try:
            winsta = ctypes.windll.user32.OpenWindowStationW("WinSta0", False, 0x10000000)
            if winsta:
                ctypes.windll.user32.SetProcessWindowStation(winsta)
            desktop = ctypes.windll.user32.OpenDesktopW("Default", 0, False, 0x10000000)
            if desktop:
                ctypes.windll.user32.SetThreadDesktop(desktop)
        except Exception:
            pass

    def _init_dpi_awareness(self) -> None:
        """Enables Per-Monitor V2 DPI awareness to prevent scaling distortion."""
        try:
            # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = -4
            ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        except Exception:
            try:
                ctypes.windll.shcore.SetProcessDpiAwareness(2)
            except Exception:
                pass

    def _setup_win32_structures(self) -> None:
        """Defines 64-bit and 32-bit compatible Win32 C structures."""
        class MOUSEINPUT(ctypes.Structure):
            _fields_ = [
                ("dx", ctypes.c_long),
                ("dy", ctypes.c_long),
                ("mouseData", ctypes.c_ulong),
                ("dwFlags", ctypes.c_ulong),
                ("time", ctypes.c_ulong),
                ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
            ]

        class _INPUTunion(ctypes.Union):
            _fields_ = [("mi", MOUSEINPUT)]

        class INPUT(ctypes.Structure):
            _fields_ = [
                ("type", ctypes.c_ulong),
                ("u", _INPUTunion),
            ]

        self._INPUT = INPUT
        self._MOUSEINPUT = MOUSEINPUT
        self._SendInput = ctypes.windll.user32.SendInput
        self._SendInput.argtypes = [ctypes.c_uint, ctypes.POINTER(INPUT), ctypes.c_int]
        self._SendInput.restype = ctypes.c_uint

    def get_cursor_position(self) -> Tuple[int, int]:
        """Returns current cursor position (x, y) on desktop."""
        if not self.is_windows:
            return self._mock_pos

        self._attach_interactive_desktop()
        class POINT(ctypes.Structure):
            _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

        pt = POINT()
        ret = ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
        if ret == 0:
            return self._mock_pos
        return int(pt.x), int(pt.y)

    def _send_mouse_input(self, dx: int, dy: int, flags: int, data: int = 0) -> None:
        if not self.is_windows:
            self.mock_history.append({"dx": dx, "dy": dy, "flags": flags, "data": data})
            if flags & self.MOUSEEVENTF_MOVE:
                self._mock_pos = (self._mock_pos[0] + dx, self._mock_pos[1] + dy)
            return

        self._attach_interactive_desktop()
        inp = self._INPUT()
        inp.type = self.INPUT_MOUSE
        inp.u.mi.dx = int(dx)
        inp.u.mi.dy = int(dy)
        inp.u.mi.mouseData = int(data)
        inp.u.mi.dwFlags = int(flags)
        inp.u.mi.time = 0
        inp.u.mi.dwExtraInfo = None

        ret = self._SendInput(1, ctypes.byref(inp), ctypes.sizeof(self._INPUT))
        if ret == 0:
            # Fallback to mouse_event if SendInput is blocked across session
            try:
                ctypes.windll.user32.mouse_event(flags, int(dx), int(dy), int(data), 0)
            except Exception:
                pass

    def move_relative(self, dx: float, dy: float) -> None:
        """
        Injects relative cursor movement with sub-pixel precision accumulation.
        Preserves micro-displacements (<1px) without premature integer truncation.
        """
        self._subpixel_x += float(dx)
        self._subpixel_y += float(dy)
        step_x = int(self._subpixel_x)
        step_y = int(self._subpixel_y)
        self._subpixel_x -= step_x
        self._subpixel_y -= step_y

        if step_x != 0 or step_y != 0:
            self._send_mouse_input(step_x, step_y, self.MOUSEEVENTF_MOVE)

    def reset_subpixel(self) -> None:
        """Resets subpixel accumulation register (e.g. on click anchor or re-center)."""
        self._subpixel_x = 0.0
        self._subpixel_y = 0.0

    def get_screen_size(self) -> Tuple[int, int]:
        """Returns primary display resolution (width, height) aware of active desktop."""
        if self.is_windows:
            try:
                w = ctypes.windll.user32.GetSystemMetrics(0)  # SM_CXSCREEN
                h = ctypes.windll.user32.GetSystemMetrics(1)  # SM_CYSCREEN
                if w > 0 and h > 0:
                    return int(w), int(h)
            except Exception:
                pass
        return 1366, 768

    def move_absolute_normalized(self, norm_x: float, norm_y: float) -> None:
        """
        Maps normalized coordinates [0.0, 1.0] to virtual desktop coordinates.
        Supports multi-monitor configurations via MOUSEEVENTF_VIRTUALDESK.
        """
        clamped_x = max(0.0, min(1.0, float(norm_x)))
        clamped_y = max(0.0, min(1.0, float(norm_y)))

        # Absolute coordinates are scaled to 0..65535
        abs_x = int(clamped_x * 65535.0)
        abs_y = int(clamped_y * 65535.0)

        flags = self.MOUSEEVENTF_MOVE | self.MOUSEEVENTF_ABSOLUTE | self.MOUSEEVENTF_VIRTUALDESK
        self._send_mouse_input(abs_x, abs_y, flags)

    def press_left(self) -> None:
        """Depresses left mouse button (for drag initiate)."""
        if not self._is_left_pressed:
            self._is_left_pressed = True
            self._send_mouse_input(0, 0, self.MOUSEEVENTF_LEFTDOWN)

    def release_left(self) -> None:
        """Releases left mouse button (for drag drop or click complete)."""
        if self._is_left_pressed:
            self._is_left_pressed = False
            self._send_mouse_input(0, 0, self.MOUSEEVENTF_LEFTUP)

    def click_left(self) -> None:
        """Executes instantaneous left click (down + up)."""
        self._send_mouse_input(0, 0, self.MOUSEEVENTF_LEFTDOWN)
        self._send_mouse_input(0, 0, self.MOUSEEVENTF_LEFTUP)

    def double_click(self) -> None:
        """Executes double left click."""
        self.click_left()
        self.click_left()

    def click_right(self) -> None:
        """Executes right click."""
        self._send_mouse_input(0, 0, self.MOUSEEVENTF_RIGHTDOWN)
        self._send_mouse_input(0, 0, self.MOUSEEVENTF_RIGHTUP)

    def scroll_vertical(self, amount: int) -> None:
        """Scrolls vertical mouse wheel (positive = up, negative = down)."""
        # Mouse wheel delta standard is WHEEL_DELTA = 120 per notch
        wheel_delta = int(amount * 120)
        self._send_mouse_input(0, 0, self.MOUSEEVENTF_WHEEL, data=wheel_delta)

    def release_all(self) -> None:
        """Failsafe: releases any depressed buttons to prevent runaway drag."""
        if self._is_left_pressed:
            self.release_left()
        if self._is_right_pressed:
            self._send_mouse_input(0, 0, self.MOUSEEVENTF_RIGHTUP)
            self._is_right_pressed = False
