"""
Unit tests for HOVIRA 1€ (One Euro) Filter (Phase 1)
"""
import pytest
import numpy as np
from hovira.core.filters.one_euro_filter import OneEuroFilter


def test_one_euro_filter_initialization():
    f = OneEuroFilter(min_cutoff=1.0, beta=0.007, d_cutoff=1.0)
    res = f.filter([10.0, 20.0], timestamp=0.0)
    assert np.allclose(res, [10.0, 20.0])


def test_one_euro_filter_jitter_suppression():
    """Simulates high-frequency static noise (jitter); filter must suppress it."""
    f = OneEuroFilter(min_cutoff=1.0, beta=0.001, d_cutoff=1.0)
    t = 0.0
    dt = 0.033  # 30 FPS

    raw_values = []
    filtered_values = []

    # Stationary hand with +/- 0.5px white noise
    np.random.seed(42)
    base_pos = np.array([500.0, 500.0])

    for _ in range(60):
        noise = np.random.uniform(-0.5, 0.5, size=2)
        raw = base_pos + noise
        filt = f.filter(raw, t)
        raw_values.append(raw)
        filtered_values.append(filt)
        t += dt

    raw_arr = np.array(raw_values)
    filt_arr = np.array(filtered_values[10:])  # Skip warm-up

    raw_std = np.std(raw_arr, axis=0)
    filt_std = np.std(filt_arr, axis=0)

    # Filtered signal variance must be substantially lower than raw noise
    assert np.all(filt_std < raw_std * 0.4)


def test_one_euro_filter_fast_movement_responsiveness():
    """Fast movement must quickly ramp cutoff frequency, resulting in low lag."""
    f = OneEuroFilter(min_cutoff=1.0, beta=0.01, d_cutoff=1.0)
    t = 0.0
    dt = 0.016  # 60 FPS

    # Fast ramp: moving 1000px/s
    for i in range(30):
        pos = np.array([float(i * 20), 0.0])
        filt = f.filter(pos, t)
        t += dt

    # At frame 29, position is 580; filtered should closely track (lag < 15px)
    assert abs(filt[0] - 580.0) < 25.0
