"""Independent forward Oracle for KernelScope truth checks (T006, PLAN 5/7.3).

This module is deliberately independent of the production code: it imports
nothing from ``kernelscope`` (in particular not ``core.inversion``,
``core.volterra`` or ``core.reconstruct``) and re-derives everything from
the mathematical definitions in PROJECT_BOOK sections 5.2-5.3 and 11:

* analytic memory-kernel formulas per fixture family (KS-A .. KS-F),
* auxiliary-state ODEs for ``C'(t) = -int_0^t K(s) C(t-s) ds``, integrated
  with an explicit fixed-step RK4 scheme (the production truth generator
  uses SciPy DOP853 instead, so agreement is a genuine cross-check),
* closed-form correlation for the single-exponential and constant kernels,
* an explicit trapezoid evaluation of the integrated equation
  ``1 - C(t) = int_0^t K(s) H(t-s) ds`` with ``H(t) = int_0^t C(u) du``,
* an explicit trapezoid one-sided cosine transform for spectra.

Family parameter conventions (PROJECT_BOOK 11.1):
  KS-A / KS-E: (A, tau)                K = A exp(-t/tau)
  KS-B / KS-F: (A1, tau1, A2, tau2)    K = A1 exp(-t/tau1) + A2 exp(-t/tau2)
  KS-C:        (A, gamma, omega)       K = A exp(-gamma t) cos(omega t)
  KS-D:        (A0,)                   K = A0
"""

from __future__ import annotations

import numpy as np

FAMILIES = ("KS-A", "KS-B", "KS-C", "KS-D", "KS-E", "KS-F")


def _letter(family: str) -> str:
    letter = family[-1].upper()
    if letter not in "ABCDEF":
        raise ValueError(f"unknown fixture family {family!r}")
    return letter


def oracle_kernel(family: str, params: tuple[float, ...], t: np.ndarray) -> np.ndarray:
    """Analytic memory kernel K(t) for a fixture family."""
    t = np.asarray(t, dtype=np.float64)
    letter = _letter(family)
    if letter in ("A", "E"):
        a, tau = params
        return a * np.exp(-t / tau)
    if letter in ("B", "F"):
        a1, tau1, a2, tau2 = params
        return a1 * np.exp(-t / tau1) + a2 * np.exp(-t / tau2)
    if letter == "C":
        a, gamma, omega = params
        return a * np.exp(-gamma * t) * np.cos(omega * t)
    (a0,) = params
    return np.full_like(t, a0)


def _derivative(family: str, params: tuple[float, ...], y: tuple[float, ...]) -> tuple:
    """Auxiliary-state ODE right-hand side (plain floats for speed).

    Each exponential kernel term A exp(-t/tau) contributes a convolution
    state q(t) = int_0^t A exp(-s/tau) C(t-s) ds with q' = A C - q/tau.
    The damped-oscillation kernel uses two states (q, r) whose transfer
    function is A (s+gamma) / ((s+gamma)^2 + omega^2). The constant kernel
    A0 gives q' = A0 C. In all cases C' = -(sum of convolution states).
    """
    letter = _letter(family)
    c = y[0]
    if letter in ("A", "E"):
        a, tau = params
        return (-y[1], a * c - y[1] / tau)
    if letter in ("B", "F"):
        a1, tau1, a2, tau2 = params
        return (-y[1] - y[2], a1 * c - y[1] / tau1, a2 * c - y[2] / tau2)
    if letter == "C":
        a, gamma, omega = params
        return (-y[1], a * c - gamma * y[1] - omega * y[2], omega * y[1] - gamma * y[2])
    (a0,) = params
    return (-y[1], a0 * c)


def oracle_correlation(
    family: str,
    params: tuple[float, ...],
    t_eval: np.ndarray,
    *,
    max_step: float = 2.5e-4,
) -> np.ndarray:
    """Reference C(t) by explicit fixed-step RK4 on the auxiliary-state ODE.

    ``t_eval`` must start at 0 and be strictly increasing. Each output
    interval is subdivided so the RK4 step never exceeds ``max_step``.
    Works for t beyond the observation window (long-time truth for T008).
    The per-family loops below are the same RK4 scheme with scalar state
    variables, written out for speed; ``_derivative`` states the ODEs.
    """
    t_eval = np.asarray(t_eval, dtype=np.float64)
    if t_eval.ndim != 1 or t_eval.size == 0 or t_eval[0] != 0.0:
        raise ValueError("t_eval must be a 1-D array starting at 0")
    if np.any(np.diff(t_eval) <= 0):
        raise ValueError("t_eval must be strictly increasing")
    letter = _letter(family)
    out = np.empty(t_eval.size)
    out[0] = 1.0
    # Substep counts per output interval (uniform grids: usually constant).
    spans = np.diff(t_eval)
    counts = np.maximum(1, np.ceil(spans / max_step).astype(int))

    if letter in ("A", "E", "D"):
        if letter == "D":
            a, inv_tau = params[0], 0.0
        else:
            a, inv_tau = params[0], 1.0 / params[1]
        c, q = 1.0, 0.0
        for i, n_sub in enumerate(counts, start=1):
            h = float(spans[i - 1]) / n_sub
            for _ in range(n_sub):
                dc1, dq1 = -q, a * c - inv_tau * q
                c2, q2 = c + 0.5 * h * dc1, q + 0.5 * h * dq1
                dc2, dq2 = -q2, a * c2 - inv_tau * q2
                c3, q3 = c + 0.5 * h * dc2, q + 0.5 * h * dq2
                dc3, dq3 = -q3, a * c3 - inv_tau * q3
                c4, q4 = c + h * dc3, q + h * dq3
                dc4, dq4 = -q4, a * c4 - inv_tau * q4
                c += (h / 6.0) * (dc1 + 2.0 * dc2 + 2.0 * dc3 + dc4)
                q += (h / 6.0) * (dq1 + 2.0 * dq2 + 2.0 * dq3 + dq4)
            out[i] = c
        return out

    if letter in ("B", "F"):
        a1, inv_tau1, a2, inv_tau2 = params[0], 1.0 / params[1], params[2], 1.0 / params[3]
        c, q1, q2 = 1.0, 0.0, 0.0
        for i, n_sub in enumerate(counts, start=1):
            h = float(spans[i - 1]) / n_sub
            for _ in range(n_sub):
                dc1 = -q1 - q2
                d1, d2 = a1 * c - inv_tau1 * q1, a2 * c - inv_tau2 * q2
                cc, x1, x2 = c + 0.5 * h * dc1, q1 + 0.5 * h * d1, q2 + 0.5 * h * d2
                dc2 = -x1 - x2
                e1, e2 = a1 * cc - inv_tau1 * x1, a2 * cc - inv_tau2 * x2
                cc, x1, x2 = c + 0.5 * h * dc2, q1 + 0.5 * h * e1, q2 + 0.5 * h * e2
                dc3 = -x1 - x2
                f1, f2 = a1 * cc - inv_tau1 * x1, a2 * cc - inv_tau2 * x2
                cc, x1, x2 = c + h * dc3, q1 + h * f1, q2 + h * f2
                dc4 = -x1 - x2
                g1, g2 = a1 * cc - inv_tau1 * x1, a2 * cc - inv_tau2 * x2
                c += (h / 6.0) * (dc1 + 2.0 * dc2 + 2.0 * dc3 + dc4)
                q1 += (h / 6.0) * (d1 + 2.0 * e1 + 2.0 * f1 + g1)
                q2 += (h / 6.0) * (d2 + 2.0 * e2 + 2.0 * f2 + g2)
            out[i] = c
        return out

    # KS-C damped oscillation
    a, gamma, omega = params
    c, q, r = 1.0, 0.0, 0.0
    for i, n_sub in enumerate(counts, start=1):
        h = float(spans[i - 1]) / n_sub
        for _ in range(n_sub):
            dc1, dq1, dr1 = -q, a * c - gamma * q - omega * r, omega * q - gamma * r
            cc, qq, rr = c + 0.5 * h * dc1, q + 0.5 * h * dq1, r + 0.5 * h * dr1
            dc2, dq2, dr2 = -qq, a * cc - gamma * qq - omega * rr, omega * qq - gamma * rr
            cc, qq, rr = c + 0.5 * h * dc2, q + 0.5 * h * dq2, r + 0.5 * h * dr2
            dc3, dq3, dr3 = -qq, a * cc - gamma * qq - omega * rr, omega * qq - gamma * rr
            cc, qq, rr = c + h * dc3, q + h * dq3, r + h * dr3
            dc4, dq4, dr4 = -qq, a * cc - gamma * qq - omega * rr, omega * qq - gamma * rr
            c += (h / 6.0) * (dc1 + 2.0 * dc2 + 2.0 * dc3 + dc4)
            q += (h / 6.0) * (dq1 + 2.0 * dq2 + 2.0 * dq3 + dq4)
            r += (h / 6.0) * (dr1 + 2.0 * dr2 + 2.0 * dr3 + dr4)
        out[i] = c
    return out


def analytic_correlation(
    family: str, params: tuple[float, ...], t: np.ndarray
) -> np.ndarray | None:
    """Closed-form C(t) where available (KS-A/KS-E and KS-D), else None.

    Single exponential: C solves C'' + C'/tau + A C = 0, C(0)=1, C'(0)=0.
    Constant kernel: C'' + A0 C = 0, so C(t) = cos(sqrt(A0) t).
    """
    t = np.asarray(t, dtype=np.float64)
    letter = _letter(family)
    if letter == "D":
        (a0,) = params
        return np.cos(np.sqrt(a0) * t)
    if letter in ("A", "E"):
        a, tau = params
        disc = 1.0 / tau**2 - 4.0 * a
        if disc > 0:  # overdamped: two real roots
            root = np.sqrt(disc)
            r1 = 0.5 * (-1.0 / tau + root)
            r2 = 0.5 * (-1.0 / tau - root)
            # C = (r2 exp(r1 t) - r1 exp(r2 t)) / (r2 - r1) satisfies C'(0)=0.
            return (r2 * np.exp(r1 * t) - r1 * np.exp(r2 * t)) / (r2 - r1)
        if disc < 0:  # underdamped
            alpha = 0.5 / tau
            beta = 0.5 * np.sqrt(-disc)
            return np.exp(-alpha * t) * (np.cos(beta * t) + (alpha / beta) * np.sin(beta * t))
        alpha = 0.5 / tau  # critically damped
        return np.exp(-alpha * t) * (1.0 + alpha * t)
    return None


def explicit_integrated_residual(
    time: np.ndarray, correlation: np.ndarray, kernel: np.ndarray
) -> float:
    """Max |1 - C_n - dt * sum_{j<n} w_j K_j H_{n-j}| by explicit trapezoid.

    H is the cumulative trapezoid integral of C (H_0 = 0) and the
    convolution uses trapezoid weights w_0 = 1/2, w_j = 1 for j >= 1,
    exactly the discretization of PROJECT_BOOK 5.3-5.4, written out here
    independently of the production operator builder. For exact truth
    sampled on the grid the residual is the O(dt^2) trapezoid error.
    """
    time = np.asarray(time, dtype=np.float64)
    correlation = np.asarray(correlation, dtype=np.float64)
    kernel = np.asarray(kernel, dtype=np.float64)
    n = time.size
    dt = float(time[1] - time[0])
    h = np.zeros(n)
    for i in range(1, n):
        h[i] = h[i - 1] + 0.5 * dt * (correlation[i] + correlation[i - 1])
    worst = 0.0
    for i in range(n):
        total = 0.0
        for j in range(i):
            weight = 0.5 if j == 0 else 1.0
            total += weight * kernel[j] * h[i - j]
        residual = abs((1.0 - correlation[i]) - dt * total)
        worst = max(worst, residual)
    return float(worst)


def oracle_spectrum(
    time: np.ndarray,
    correlation: np.ndarray,
    omega: np.ndarray,
    *,
    window: str | None = None,
) -> np.ndarray:
    """S(omega) = 2 int_0^T C(t) cos(omega t) dt by explicit trapezoid.

    ``window="hann"`` multiplies C by 0.5 * (1 + cos(pi t / T)) first
    (one-sided Hann taper, 1 at t=0 and 0 at t=T), matching the
    production spectrum definition so the two can be compared.
    """
    time = np.asarray(time, dtype=np.float64)
    correlation = np.asarray(correlation, dtype=np.float64)
    omega = np.asarray(omega, dtype=np.float64)
    values = correlation.copy()
    if window is not None:
        if window != "hann":
            raise ValueError(f"unknown window {window!r}")
        horizon = float(time[-1])
        values = values * 0.5 * (1.0 + np.cos(np.pi * time / horizon))
    dt = float(time[1] - time[0])
    weights = np.full(time.size, dt)
    weights[0] *= 0.5
    weights[-1] *= 0.5
    return 2.0 * (np.cos(np.outer(omega, time)) @ (weights * values))
