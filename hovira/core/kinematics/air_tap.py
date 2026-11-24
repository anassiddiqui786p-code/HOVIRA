"""
HOVIRA Dynamic Index Air-Tap Kinematics Engine
Detects rapid ballistic flexion-rebound gestures with sub-pixel coordinate freezing.
"""
from enum import IntEnum
from typing import Optional, Tuple
import numpy as np


class AirTapState(IntEnum):
    IDLE = 0
    FLEXING = 1
    REBOUNDING = 2


class AirTapDetector:
    """
    Detects dynamic index finger air-taps using angular velocity and joint deflection.
    Maintains coordinate lock during tap execution to guarantee zero cursor drift.
    """

    MIN_DEFLECTION_DEG = 10.0      # Angular deflection from baseline to initiate tap latch
    PEAK_DEFLECTION_DEG = 20.0     # Minimum peak deflection required for valid tap
    MIN_FLEX_VELOCITY = 120.0      # Min angular velocity (deg/s) on down-stroke
    MAX_TAP_DURATION_MS = 260.0    # Maximum elapsed time for complete tap-and-rebound cycle
    MIN_TAP_DURATION_MS = 40.0     # Minimum elapsed time to filter optical noise
    RETURN_TOLERANCE_DEG = 8.0     # Return angle within baseline + tolerance (<= 8 deg deflection)
    DOUBLE_TAP_WINDOW_MS = 340.0   # Window between successive taps for double-click

    def __init__(self):
        self._state = AirTapState.IDLE
        self._baseline_curl = 15.0
        self._prev_curl: Optional[float] = None
        self._prev_timestamp_us: Optional[int] = None
        self._tap_start_us: Optional[int] = None
        self._peak_curl = 0.0
        self._last_completed_tap_us: Optional[int] = None
        self._is_tap_completed = False
        self._is_double_tap = False

    def reset(self) -> None:
        self._state = AirTapState.IDLE
        self._baseline_curl = 15.0
        self._prev_curl = None
        self._prev_timestamp_us = None
        self._tap_start_us = None
        self._peak_curl = 0.0
        self._last_completed_tap_us = None
        self._is_tap_completed = False
        self._is_double_tap = False

    @property
    def is_in_progress(self) -> bool:
        """Returns True if an air-tap down-or-up stroke is active (coordinates must be frozen)."""
        return self._state != AirTapState.IDLE

    @property
    def is_tap_completed(self) -> bool:
        """True for exactly one evaluation frame when a valid air-tap completes."""
        return self._is_tap_completed

    @property
    def is_double_tap(self) -> bool:
        """True if the completed tap is the second tap in a double-click window."""
        return self._is_double_tap

    def update(self, current_curl: float, timestamp_us: int, is_index_pointing: bool) -> Tuple[bool, bool, bool]:
        """
        Updates the air-tap detector state machine.
        Returns: (in_progress, is_single_click, is_double_click)
        """
        self._is_tap_completed = False
        self._is_double_tap = False

        if self._prev_timestamp_us is None or self._prev_curl is None:
            self._prev_timestamp_us = timestamp_us
            self._prev_curl = current_curl
            self._baseline_curl = max(5.0, min(current_curl, 35.0))
            return False, False, False

        dt_s = max(1e-4, (timestamp_us - self._prev_timestamp_us) / 1_000_000.0)
        angular_vel = (current_curl - self._prev_curl) / dt_s  # positive = flexing, negative = extending

        # If not pointing at all, reset tap state
        if not is_index_pointing:
            self._state = AirTapState.IDLE
            self._tap_start_us = None
            self._prev_timestamp_us = timestamp_us
            self._prev_curl = current_curl
            return False, False, False

        # State Machine Evaluation
        if self._state == AirTapState.IDLE:
            # Update baseline when finger is stationary
            if abs(angular_vel) < 45.0 and current_curl < 40.0:
                self._baseline_curl = 0.92 * self._baseline_curl + 0.08 * current_curl

            deflection = current_curl - self._baseline_curl
            if deflection >= self.MIN_DEFLECTION_DEG and angular_vel >= self.MIN_FLEX_VELOCITY:
                # Flexion trigger detected
                self._state = AirTapState.FLEXING
                self._tap_start_us = timestamp_us
                self._peak_curl = current_curl

        elif self._state == AirTapState.FLEXING:
            elapsed_ms = (timestamp_us - self._tap_start_us) / 1000.0
            if current_curl > self._peak_curl:
                self._peak_curl = current_curl

            if elapsed_ms > self.MAX_TAP_DURATION_MS or current_curl > 85.0:
                # Timed out or finger curled too deep (e.g. user made a fist)
                self._state = AirTapState.IDLE
                self._tap_start_us = None
            elif angular_vel < -40.0 and (self._peak_curl - self._baseline_curl) >= self.PEAK_DEFLECTION_DEG:
                # Velocity inverted: transition to rebound
                self._state = AirTapState.REBOUNDING
                if current_curl <= (self._baseline_curl + self.RETURN_TOLERANCE_DEG):
                    if elapsed_ms >= self.MIN_TAP_DURATION_MS:
                        self._is_tap_completed = True
                        if self._last_completed_tap_us is not None:
                            interval_ms = (timestamp_us - self._last_completed_tap_us) / 1000.0
                            if interval_ms <= self.DOUBLE_TAP_WINDOW_MS:
                                self._is_double_tap = True
                                self._last_completed_tap_us = None
                            else:
                                self._last_completed_tap_us = timestamp_us
                        else:
                            self._last_completed_tap_us = timestamp_us

                    self._state = AirTapState.IDLE
                    self._tap_start_us = None

        elif self._state == AirTapState.REBOUNDING:
            elapsed_ms = (timestamp_us - self._tap_start_us) / 1000.0
            if elapsed_ms > self.MAX_TAP_DURATION_MS:
                self._state = AirTapState.IDLE
                self._tap_start_us = None
            elif current_curl <= (self._baseline_curl + self.RETURN_TOLERANCE_DEG):
                # Return completed within timing envelope
                if elapsed_ms >= self.MIN_TAP_DURATION_MS:
                    self._is_tap_completed = True
                    # Check double click
                    if self._last_completed_tap_us is not None:
                        interval_ms = (timestamp_us - self._last_completed_tap_us) / 1000.0
                        if interval_ms <= self.DOUBLE_TAP_WINDOW_MS:
                            self._is_double_tap = True
                            self._last_completed_tap_us = None
                        else:
                            self._last_completed_tap_us = timestamp_us
                    else:
                        self._last_completed_tap_us = timestamp_us

                self._state = AirTapState.IDLE
                self._tap_start_us = None

        self._prev_timestamp_us = timestamp_us
        self._prev_curl = current_curl

        return self.is_in_progress, self._is_tap_completed and not self._is_double_tap, self._is_double_tap
