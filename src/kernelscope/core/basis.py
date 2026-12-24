"""Cubic B-spline basis and regularization penalties (BOOK 5.4-5.5, SPEC 1.1).

Knot placement (ADR-001, ADR-004): clamped knots with interior knots at
quadratic spacing, concentrated near t=0 where memory kernels vary fastest
and where the Volterra operator identifies them best; uniform knots waste
resolution on the decayed tail and leave tail coefficients nearly
unidentifiable. A minimum interior-knot gap of max(dt, 0.010 * t_max) is
enforced: basis functions narrower than ~0.8% of the observation window are
not identifiable at 60 dB noise and their coefficients dominate the noisy
kernel error (ADR-004 tuning evidence; gap fraction re-selected
0.008 -> 0.010 on the tuning seed set in ADR-009, where it improves the
oracle-lambda bound itself). BOOK does not specify knot placement;
ADR-001/004/009 knot placement is recorded in SPEC 1.1 (ADR-010),
accepted with caveat by final review R1.
"""

from __future__ import annotations

import numpy as np
from scipy.interpolate import BSpline

DEGREE = 3
# ADR-004/009: minimum interior-knot gap as a fraction of the window.
MIN_INTERIOR_GAP_FRACTION = 0.010


def make_knots(t_max: float, n_basis: int, dt: float | None = None) -> np.ndarray:
    """Clamped cubic B-spline knots on [0, t_max] for n_basis coefficients."""
    if n_basis < DEGREE + 1:
        raise ValueError(f"n_basis={n_basis} < {DEGREE + 1}")
    if t_max <= 0:
        raise ValueError("t_max must be positive")
    n_interior = n_basis - DEGREE - 1
    if n_interior > 0:
        u = np.linspace(0.0, 1.0, n_interior + 2)[1:-1]
        interior = t_max * u**2
        min_gap = max(dt or 0.0, MIN_INTERIOR_GAP_FRACTION * t_max)
        interior = _enforce_min_gap(interior, t_max, min_gap)
    else:
        interior = np.empty(0)
    return np.concatenate(
        [np.zeros(DEGREE + 1), interior, np.full(DEGREE + 1, t_max)]
    )


def _enforce_min_gap(interior: np.ndarray, t_max: float, dt: float) -> np.ndarray:
    x = interior.copy()
    for i in range(x.size):
        floor = (x[i - 1] if i else 0.0) + dt
        if x[i] < floor:
            x[i] = floor
    if x[-1] > t_max - dt:
        x[-1] = t_max - dt
        for i in range(x.size - 2, -1, -1):
            x[i] = min(x[i], x[i + 1] - dt)
    if x[0] <= 0 or np.any(np.diff(x) <= 0):
        # Degenerate grid/basis combination: fall back to uniform interior knots.
        x = np.linspace(0.0, t_max, x.size + 2)[1:-1]
    return x


def bspline_basis(time: np.ndarray, knots: np.ndarray, n_basis: int) -> np.ndarray:
    """Design matrix B with B[n, j] = basis_j(time[n]); rows sum to 1."""
    t = np.clip(np.asarray(time, dtype=np.float64), knots[DEGREE], knots[-DEGREE - 1])
    basis = np.empty((t.size, n_basis))
    for j in range(n_basis):
        coeff = np.zeros(n_basis)
        coeff[j] = 1.0
        basis[:, j] = BSpline(knots, coeff, DEGREE, extrapolate=False)(t)
    return np.nan_to_num(basis, nan=0.0)


def evaluate_kernel(time: np.ndarray, knots: np.ndarray, coefficients: np.ndarray) -> np.ndarray:
    """Evaluate K(t) = B(t) a on an arbitrary grid inside the knot span."""
    basis = bspline_basis(time, knots, coefficients.size)
    return basis @ coefficients


def second_difference_matrix(n_basis: int) -> np.ndarray:
    """D2 with rows [1, -2, 1] (BOOK 5.5)."""
    if n_basis < 3:
        raise ValueError("n_basis must be >= 3 for second differences")
    d2 = np.zeros((n_basis - 2, n_basis))
    idx = np.arange(n_basis - 2)
    d2[idx, idx] = 1.0
    d2[idx, idx + 1] = -2.0
    d2[idx, idx + 2] = 1.0
    return d2


def continuous_second_derivative_penalty(
    knots: np.ndarray, n_basis: int, weight_power: float = 0.0
) -> np.ndarray:
    """Rows R with ||R a||^2 = int w(t) (K''(t))^2 dt, w=(t/t_max)^p.

    SPEC 1.1 / ADR-010: evaluated as the continuous-penalty alternative
    to the coefficient second-difference D2. Gauss-Legendre quadrature
    (4 points per knot span; K'' is piecewise linear for cubic splines,
    so this is exact for p=0). Production inversion retains D2: on the
    independent tuning/validation sets the continuous penalty's
    oracle-lambda bound is worse (see ADR-010 / reports/gk2_tuning.md),
    so adopting it would weaken accuracy, not strengthen it.
    Requires knots[-1] > 0, weight_power >= 0, len(knots) = n_basis+4.
    """
    if knots[-1] <= 0 or weight_power < 0 or len(knots) != n_basis + DEGREE + 1:
        raise ValueError("invalid knots / weight_power for continuous penalty")
    spans = [
        (knots[i], knots[i + 1])
        for i in range(len(knots) - 1)
        if knots[i + 1] > knots[i]
    ]
    gx, gw = np.polynomial.legendre.leggauss(4)
    ts, ws = [], []
    for a, b in spans:
        ts.extend(0.5 * (a + b) + 0.5 * (b - a) * gx)
        ws.extend(0.5 * (b - a) * gw)
    ts = np.array(ts)
    ws = np.array(ws) * (ts / knots[-1]) ** weight_power
    d2_basis = np.empty((ts.size, n_basis))
    for j in range(n_basis):
        coeff = np.zeros(n_basis)
        coeff[j] = 1.0
        d2_basis[:, j] = BSpline(knots, coeff, DEGREE, extrapolate=False).derivative(2)(ts)
    return d2_basis * np.sqrt(ws)[:, None]
