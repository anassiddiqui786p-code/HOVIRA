"""
HOVIRA Non-Linear Cursor Acceleration Engine
Implements sigmoid transfer curve for ballistic movement and fine-grain deadzone control.
"""
import math
from typing import Tuple
import numpy as np


class AccelerationEngine:
    """
    Transforms raw displacement into ballistic, accelerated cursor movement.
    Provides sub-pixel precision at slow speeds and rapid screen traversal at high speeds.
    """

    def __init__(
        self,
        sensitivity: float = 1.0,
        deadzone_speed: float = 0.0,      # Default 0.0: sub-pixel micro-movements are never suppressed
        g_max: float = 2.0,               # Maximum ballistic speed multiplier (ergonomic, non-erratic cap)
        v_mid: float = 380.0,             # Midpoint velocity for sigmoid inflection (px/s)
        sigma: float = 120.0,             # Curve smoothness
    ):
        self.sensitivity = float(sensitivity)
        self.deadzone_speed = float(deadzone_speed)
        self.g_max = float(g_max)
        self.v_mid = float(v_mid)
        self.sigma = float(sigma)

    def compute_acceleration_gain(self, speed: float) -> float:
        """Computes smooth, precision-preserving ballistic gain multiplier G(V)."""
        if self.deadzone_speed > 0.0 and speed <= self.deadzone_speed:
            return 0.0

        # At slow precision speeds (< 100 px/s), maintain calm 1:1 precision mapping
        if speed <= 100.0:
            return 1.0

        # Sigmoid transfer function smoothly blending from 1.0 up to g_max
        try:
            exp_term = math.exp(-((speed - self.v_mid) / self.sigma))
            gain = 1.0 + (self.g_max - 1.0) / (1.0 + exp_term)
        except OverflowError:
            gain = self.g_max if speed > self.v_mid else 1.0

        return gain

    def accelerate(self, delta_x: float, delta_y: float, dt: float) -> Tuple[float, float]:
        """
        Applies non-linear acceleration curve to raw delta displacement over interval dt.
        Returns (accelerated_dx, accelerated_dy).
        """
        if dt <= 0.0:
            dt = 1e-4

        raw_dist = math.sqrt(delta_x * delta_x + delta_y * delta_y)
        speed = raw_dist / dt

        if speed <= self.deadzone_speed:
            return 0.0, 0.0

        gain = self.compute_acceleration_gain(speed)
        factor = gain * self.sensitivity

        return delta_x * factor, delta_y * factor
