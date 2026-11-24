"""
Unit tests for HOVIRA Cursor Acceleration Engine (Phase 2)
"""
import pytest
from hovira.desktop.input.acceleration import AccelerationEngine


def test_acceleration_deadzone():
    engine = AccelerationEngine(deadzone_speed=10.0)
    # Slow movement below deadzone should produce 0
    dx, dy = engine.accelerate(0.1, 0.1, dt=0.033)
    assert dx == 0.0
    assert dy == 0.0


def test_acceleration_ballistic_curve():
    engine = AccelerationEngine(sensitivity=1.0, g_max=3.2, v_mid=400.0, sigma=100.0)
    dt = 0.033

    # Moderate movement: 300 px/s
    dx1, dy1 = engine.accelerate(10.0, 0.0, dt=dt)
    speed1 = 10.0 / dt
    gain1 = engine.compute_acceleration_gain(speed1)

    # Ballistic movement: 1200 px/s
    dx2, dy2 = engine.accelerate(40.0, 0.0, dt=dt)
    speed2 = 40.0 / dt
    gain2 = engine.compute_acceleration_gain(speed2)

    # High speed should yield significantly greater gain than moderate speed
    assert gain2 > gain1
    assert gain2 <= 3.2
    assert gain1 >= 1.0
