"""
Unit tests for HOVIRA AirTapDetector (Dynamic Left Click Engine).
"""
import pytest
from hovira.core.kinematics.air_tap import AirTapDetector, AirTapState


def test_air_tap_dynamic_flexion_and_rebound():
    detector = AirTapDetector()
    t_us = 1_000_000

    # Step 1: Baseline steady pointing at 15 degrees curl for 5 frames
    for _ in range(5):
        in_prog, click, dbl = detector.update(15.0, t_us, is_index_pointing=True)
        assert not in_prog
        assert not click
        assert not dbl
        t_us += 16_667  # ~60 FPS

    # Step 2: Rapid down-stroke: 15 -> 28 -> 42 degrees (delta = 27 deg in 33 ms -> ~810 deg/s)
    in_prog, click, dbl = detector.update(28.0, t_us, is_index_pointing=True)
    assert in_prog  # Should latch coordinates immediately!
    assert not click
    t_us += 16_667

    in_prog, click, dbl = detector.update(42.0, t_us, is_index_pointing=True)
    assert in_prog
    assert not click
    t_us += 16_667

    # Step 3: Elastic return: 42 -> 25 -> 16 degrees within 33 ms
    in_prog, click, dbl = detector.update(25.0, t_us, is_index_pointing=True)
    assert in_prog
    assert not click
    t_us += 16_667

    in_prog, click, dbl = detector.update(16.0, t_us, is_index_pointing=True)
    # Tap complete!
    assert not in_prog
    assert click
    assert not dbl


def test_air_tap_ignores_slow_bending():
    detector = AirTapDetector()
    t_us = 1_000_000

    # Slowly bend finger from 15 to 45 deg over 1.0 second (30 deg/s)
    for curl in range(15, 46):
        in_prog, click, dbl = detector.update(float(curl), t_us, is_index_pointing=True)
        assert not click
        t_us += 33_333

    assert not detector.is_in_progress
    assert not detector.is_tap_completed


def test_air_tap_aborts_on_full_fist_curl():
    detector = AirTapDetector()
    t_us = 1_000_000

    # Steady pointing
    detector.update(15.0, t_us, is_index_pointing=True)
    t_us += 16_667

    # Rapid motion straight into full curl (fist / 95 deg)
    detector.update(35.0, t_us, is_index_pointing=True)
    t_us += 16_667
    in_prog, click, dbl = detector.update(95.0, t_us, is_index_pointing=False)

    # Should abort immediately with no click
    assert not in_prog
    assert not click


def test_double_air_tap_cadence():
    detector = AirTapDetector()
    t_us = 1_000_000

    # Baseline pointing
    for _ in range(5):
        detector.update(14.0, t_us, is_index_pointing=True)
        t_us += 16_667

    # Tap 1: 14 -> 28 -> 40 -> 24 -> 15 (elapsed ~66ms)
    detector.update(28.0, t_us, is_index_pointing=True)
    t_us += 16_667
    detector.update(40.0, t_us, is_index_pointing=True)
    t_us += 16_667
    detector.update(24.0, t_us, is_index_pointing=True)
    t_us += 16_667
    _, click1, dbl1 = detector.update(15.0, t_us, is_index_pointing=True)
    assert click1
    assert not dbl1
    t_us += 40_000

    # Tap 2: 15 -> 30 -> 42 -> 25 -> 15 (100ms after Tap 1)
    detector.update(30.0, t_us, is_index_pointing=True)
    t_us += 16_667
    detector.update(42.0, t_us, is_index_pointing=True)
    t_us += 16_667
    detector.update(25.0, t_us, is_index_pointing=True)
    t_us += 16_667
    _, click2, dbl2 = detector.update(15.0, t_us, is_index_pointing=True)
    assert not click2
    assert dbl2  # Double click confirmed!
