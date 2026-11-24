"""
Unit tests for HOVIRA Adaptive Cursor Lock (Phase 1)
"""
import pytest
import numpy as np
from hovira.core.filters.deadzone import AdaptiveCursorLock, LockState


def test_lock_transition_after_stillness():
    lock = AdaptiveCursorLock(
        lock_velocity_thresh=25.0,
        lock_duration_ms=150.0,
        breakout_disp_thresh=12.0,
        breakout_velocity_thresh=55.0,
        breakout_duration_ms=35.0
    )

    t = 0.0
    pos = np.array([500.0, 500.0])

    # Unlocked initially
    p, is_locked = lock.update(pos, velocity=100.0, timestamp_ms=t)
    assert not is_locked
    assert lock.state == LockState.UNLOCKED

    # Hand slows down to 10px/s at t=50ms
    t = 50.0
    p, is_locked = lock.update(pos, velocity=10.0, timestamp_ms=t)
    assert lock.state == LockState.LOCK_VERIFYING

    # Still slow at t=150ms (only 100ms elapsed) -> Still verifying
    t = 150.0
    p, is_locked = lock.update(pos, velocity=10.0, timestamp_ms=t)
    assert lock.state == LockState.LOCK_VERIFYING

    # At t=210ms (160ms elapsed > 150ms threshold) -> Transition to LOCKED
    t = 210.0
    p, is_locked = lock.update(pos, velocity=8.0, timestamp_ms=t)
    assert is_locked is True
    assert lock.state == LockState.LOCKED


def test_locked_state_suppresses_drift():
    lock = AdaptiveCursorLock(
        lock_velocity_thresh=25.0,
        lock_duration_ms=100.0,
        breakout_disp_thresh=15.0
    )

    # Force into locked state at [500, 500]
    lock.update([500.0, 500.0], velocity=10.0, timestamp_ms=0.0)
    lock.update([500.0, 500.0], velocity=10.0, timestamp_ms=120.0)
    assert lock.is_locked

    # Drift by 3px with low velocity
    out_pos, is_locked = lock.update([503.0, 502.0], velocity=5.0, timestamp_ms=150.0)
    assert is_locked is True
    # Output must strictly remain at the locked position [500, 500]!
    assert np.allclose(out_pos, [500.0, 500.0])


def test_intentional_breakout():
    lock = AdaptiveCursorLock(
        lock_velocity_thresh=25.0,
        lock_duration_ms=100.0,
        breakout_disp_thresh=15.0,
        breakout_velocity_thresh=50.0,
        breakout_duration_ms=30.0
    )

    # Lock at [500, 500]
    lock.update([500.0, 500.0], velocity=10.0, timestamp_ms=0.0)
    lock.update([500.0, 500.0], velocity=10.0, timestamp_ms=110.0)
    assert lock.is_locked

    # Intentional breakout movement: disp=30px, velocity=200px/s
    t = 150.0
    out_pos, is_locked = lock.update([530.0, 500.0], velocity=200.0, timestamp_ms=t)
    assert lock.state == LockState.UNLOCK_VERIFYING

    # Sustained breakout after 35ms
    t = 185.0
    out_pos, is_locked = lock.update([540.0, 500.0], velocity=220.0, timestamp_ms=t)
    assert lock.state == LockState.UNLOCKED
    assert is_locked is False
    assert np.allclose(out_pos, [540.0, 500.0])
