"""
HOVIRA 1€ (One Euro) Filter
Precise, zero-lag adaptive low-pass filter with dynamic cutoff frequency.
Eliminates static jitter during slow movement and minimizes lag during ballistic movement.
Reference: Casiez et al., "1€ Filter: A Simple Speed-based Low-pass Filter for Noisy Input in HCI"
"""
import math
from typing import Optional, Union
import numpy as np


class LowPassFilter:
    """First-order low-pass filter with variable sample intervals."""

    def __init__(self, alpha: float = 1.0):
        self._y: Optional[np.ndarray] = None
        self._alpha = alpha

    def reset(self) -> None:
        self._y = None

    def filter(self, value: np.ndarray, alpha: float) -> np.ndarray:
        if self._y is None:
            self._y = np.array(value, dtype=np.float64)
        else:
            self._y = alpha * np.array(value, dtype=np.float64) + (1.0 - alpha) * self._y
        return self._y

    @property
    def last_value(self) -> Optional[np.ndarray]:
        return self._y


class OneEuroFilter:
    """
    1€ Filter implementation with microsecond timestamp support and multi-dimensional arrays.
    """

    def __init__(
        self,
        min_cutoff: float = 1.2,
        beta: float = 0.007,
        d_cutoff: float = 1.0,
    ):
        """
        min_cutoff: Minimum cutoff frequency (Hz). Controls jitter reduction at near-zero velocity.
        beta: Speed coefficient. Higher values eliminate lag during fast hand movement.
        d_cutoff: Cutoff frequency for derivative (velocity) calculation (Hz).
        """
        self.min_cutoff = float(min_cutoff)
        self.beta = float(beta)
        self.d_cutoff = float(d_cutoff)

        self._x_filter = LowPassFilter()
        self._dx_filter = LowPassFilter()
        self._last_time: Optional[float] = None

    def reset(self) -> None:
        self._x_filter.reset()
        self._dx_filter.reset()
        self._last_time = None

    @staticmethod
    def _alpha(cutoff: float, dt: float) -> float:
        """Computes exponential smoothing factor alpha = 1 / (1 + 1 / (2*pi * fc * dt))."""
        if dt <= 0.0:
            return 1.0
        tau = 1.0 / (2.0 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)

    def filter(self, x: Union[float, np.ndarray], timestamp: float) -> Union[float, np.ndarray]:
        """
        Filters input x at given timestamp (seconds).
        Accepts float, List, or np.ndarray.
        """
        is_scalar = np.isscalar(x) or isinstance(x, (int, float))
        x_arr = np.atleast_1d(np.array(x, dtype=np.float64))

        if self._last_time is None:
            self._last_time = timestamp
            res = self._x_filter.filter(x_arr, 1.0)
            return float(res[0]) if is_scalar else res

        dt = timestamp - self._last_time
        self._last_time = timestamp

        # Guard against clock jitter or backwards timestamps
        if dt < 1e-5:
            dt = 1e-4

        # 1. Estimate filtered derivative (velocity)
        prev_x = self._x_filter.last_value
        if prev_x is None:
            dx = np.zeros_like(x_arr)
        else:
            dx = (x_arr - prev_x) / dt

        alpha_d = self._alpha(self.d_cutoff, dt)
        filtered_dx = self._dx_filter.filter(dx, alpha_d)

        # 2. Compute dynamic cutoff frequency based on velocity magnitude
        speed = float(np.linalg.norm(filtered_dx))
        cutoff = self.min_cutoff + self.beta * speed

        # 3. Filter position with adaptive cutoff
        alpha_x = self._alpha(cutoff, dt)
        res = self._x_filter.filter(x_arr, alpha_x)
        return float(res[0]) if is_scalar else res
