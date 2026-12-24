"""Integrated Volterra discretization (BOOK 5.3-5.4, FR04).

H_n = dt * (C_0/2 + C_1 + ... + C_{n-1} + C_n/2),  H_0 = 0
b_n = 1 - C_n ~= dt * sum_{j=0}^{n-1} w_j K_j H_{n-j},
with trapezoid weights w_0 = 1/2 and w_j = 1 for j >= 1. The j = n term
vanishes because H_0 = 0.
"""

from __future__ import annotations

import numpy as np
from scipy.linalg import toeplitz

from kernelscope.core.types import VolterraSystem, as_real_float_array


def trapezoid_integral(time: np.ndarray, correlation: np.ndarray) -> np.ndarray:
    """Cumulative trapezoid integral H(t) = int_0^t C(u) du, H[0] = 0."""
    dt = float(time[1] - time[0])
    h = np.zeros_like(correlation, dtype=np.float64)
    h[1:] = np.cumsum(0.5 * dt * (correlation[1:] + correlation[:-1]))
    return h


def convolution_matrix(integrated: np.ndarray, dt: float) -> np.ndarray:
    """A[n, j] = dt * w_j * H[n-j] for j < n, else 0 (w_0 = 1/2, w_j = 1)."""
    n = integrated.size
    first_col = dt * integrated.copy()
    first_col[0] = 0.0  # H_0 = 0; diagonal term vanishes
    first_row = np.zeros(n)
    a = toeplitz(first_col, first_row)
    a[:, 0] *= 0.5  # trapezoid endpoint weight w_0
    return a


def build_integrated_volterra_operator(
    time: np.ndarray,
    correlation: np.ndarray,
    *,
    input_sha256: str = "",
    synthetic: bool = False,
) -> VolterraSystem:
    time = as_real_float_array(time, "time")
    correlation = as_real_float_array(correlation, "correlation")
    if time.ndim != 1 or correlation.shape != time.shape or time.size < 2:
        raise ValueError("time and correlation must be equal-length 1-D arrays, size >= 2")
    dt = float(time[1] - time[0])
    integrated = trapezoid_integral(time, correlation)
    return VolterraSystem(
        time=time,
        correlation=correlation,
        integrated=integrated,
        convolution=convolution_matrix(integrated, dt),
        rhs=1.0 - correlation,
        dt=dt,
        input_sha256=input_sha256,
        synthetic=synthetic,
    )


def design_matrix(system: VolterraSystem, basis: np.ndarray) -> np.ndarray:
    """X = A B so that X a ~= b for kernel coefficients a (BOOK 5.4)."""
    return system.convolution @ basis
