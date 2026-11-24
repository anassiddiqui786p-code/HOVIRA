"""
HOVIRA Adaptive Deadzone & Cursor Lock Engine
Implements velocity-threshold lock/unlock state machine with temporal hysteresis.
"""
from enum import IntEnum
from typing import Optional, Tuple
import numpy as np


class LockState(IntEnum):
    UNLOCKED = 0
    LOCK_VERIFYING = 1
    LOCKED = 2
    UNLOCK_VERIFYING = 3


class AdaptiveCursorLock:
    """
    Manages intelligent cursor stillness:
    - Locks cursor when hand becomes stationary (velocity < V_lock for 150ms).
    - Unlocks cursor when intentional movement resumes (displacement > D_breakout for 35ms).
    - Prevents cursor drift during clicks via pinch anchoring.
    """

    def __init__(
        self,
        lock_velocity_thresh: float = 25.0,     # px/s or normalized units/s
        lock_duration_ms: float = 150.0,        # continuous stillness required to lock
        breakout_disp_thresh: float = 12.0,     # px or normalized units to initiate breakout
        breakout_velocity_thresh: float = 55.0, # velocity required during breakout
        breakout_duration_ms: float = 35.0,     # duration required to confirm unlock
    ):
        self.lock_velocity_thresh = lock_velocity_thresh
        self.lock_duration_ms = lock_duration_ms
        self.breakout_disp_thresh = breakout_disp_thresh
        self.breakout_velocity_thresh = breakout_velocity_thresh
        self.breakout_duration_ms = breakout_duration_ms

        self._state = LockState.UNLOCKED
        self._locked_position: Optional[np.ndarray] = None
        self._lock_candidate_time_ms: Optional[float] = None
        self._unlock_candidate_time_ms: Optional[float] = None

    @property
    def state(self) -> LockState:
        return self._state

    @property
    def is_locked(self) -> bool:
        return self._state in [LockState.LOCKED, LockState.UNLOCK_VERIFYING]

    def reset(self) -> None:
        self._state = LockState.UNLOCKED
        self._locked_position = None
        self._lock_candidate_time_ms = None
        self._unlock_candidate_time_ms = None

    def update(self, current_pos: np.ndarray, velocity: float, timestamp_ms: float) -> Tuple[np.ndarray, bool]:
        """
        Processes current position and velocity.
        Returns (dispatched_position, is_locked).
        If locked, returns locked_position with zero drift.
        """
        curr = np.array(current_pos, dtype=np.float64)

        if self._state == LockState.UNLOCKED:
            if velocity < self.lock_velocity_thresh:
                self._state = LockState.LOCK_VERIFYING
                self._lock_candidate_time_ms = timestamp_ms
            return curr, False

        elif self._state == LockState.LOCK_VERIFYING:
            if velocity >= self.lock_velocity_thresh:
                self._state = LockState.UNLOCKED
                self._lock_candidate_time_ms = None
                return curr, False
            else:
                ref_time = self._lock_candidate_time_ms if self._lock_candidate_time_ms is not None else timestamp_ms
                elapsed = timestamp_ms - ref_time
                if elapsed >= self.lock_duration_ms:
                    self._state = LockState.LOCKED
                    self._locked_position = curr.copy()
                    return self._locked_position, True
                return curr, False

        elif self._state == LockState.LOCKED:
            assert self._locked_position is not None
            disp = np.linalg.norm(curr - self._locked_position)
            if disp > self.breakout_disp_thresh and velocity > self.breakout_velocity_thresh:
                self._state = LockState.UNLOCK_VERIFYING
                self._unlock_candidate_time_ms = timestamp_ms
            return self._locked_position, True

        elif self._state == LockState.UNLOCK_VERIFYING:
            assert self._locked_position is not None
            disp = np.linalg.norm(curr - self._locked_position)
            if disp <= self.breakout_disp_thresh or velocity <= self.breakout_velocity_thresh:
                # Noise blip, stay locked
                self._state = LockState.LOCKED
                self._unlock_candidate_time_ms = None
                return self._locked_position, True
            else:
                ref_time = self._unlock_candidate_time_ms if self._unlock_candidate_time_ms is not None else timestamp_ms
                elapsed = timestamp_ms - ref_time
                if elapsed >= self.breakout_duration_ms:
                    self._state = LockState.UNLOCKED
                    self._locked_position = None
                    self._unlock_candidate_time_ms = None
                    return curr, False
                return self._locked_position, True

        return curr, False
