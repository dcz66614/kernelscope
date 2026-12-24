"""Correlation-derived spectrum (BOOK 5.9, FR09).

One-sided cosine transform of a normalized real autocorrelation,

    S(omega) = 2 * int_0^T C(t) cos(omega t) dt,

by trapezoid integration on the sample grid. The result is always
labelled ``FINITE_HORIZON``: a finite integration window does not give a
converged spectrum, and no quantum correction, response factor or
instrument broadening is included. It must not be presented as an IR,
Raman or VSFG spectrum.

An optional one-sided Hann taper ``w(t) = 0.5 * (1 + cos(pi t / T))``
(1 at t=0, 0 at t=T) may be applied; whether it was used and its
parameters are recorded on the result. No renormalization is applied
after windowing. Frequency unit is rad/<time_unit> (angular frequency).
"""

from __future__ import annotations

import numpy as np

from kernelscope.core.types import Spectrum, SpectrumOptions, Status, as_real_float_array

_OMEGA_BLOCK = 128  # chunk the cosine matrix to bound memory


def compute_correlation_spectrum(
    time: np.ndarray,
    correlation: np.ndarray,
    options: SpectrumOptions | None = None,
    *,
    time_unit: str = "ps",
    input_sha256: str = "",
    synthetic: bool = False,
) -> Spectrum:
    options = options or SpectrumOptions()
    time = as_real_float_array(time, "time")
    correlation = as_real_float_array(correlation, "correlation")
    if time.ndim != 1 or correlation.shape != time.shape or time.size < 2:
        raise ValueError("time and correlation must be equal-length 1-D arrays, size >= 2")
    if not (np.all(np.isfinite(time)) and np.all(np.isfinite(correlation))):
        raise ValueError("time and correlation must be finite")
    diffs = np.diff(time)
    dt = float(diffs[0])
    if dt <= 0 or np.max(np.abs(diffs - dt)) > 1e-5 * dt + 1e-12:
        raise ValueError("time grid must be uniform and strictly increasing")
    if options.window not in (None, "hann"):
        raise ValueError(f"window={options.window!r} not supported (None or 'hann')")

    if abs(float(time[0])) > 1e-12 * max(1.0, abs(float(time[-1]))):
        raise ValueError("time grid must start at 0 (no silent shift)")
    horizon = float(time[-1] - time[0])
    values = correlation.copy()
    if options.window == "hann":
        values = values * 0.5 * (1.0 + np.cos(np.pi * (time - time[0]) / horizon))
        window_params = {
            "type": "hann",
            "formula": "0.5*(1+cos(pi*t/T))",
            "horizon": horizon,
            "renormalized": False,
        }
    else:
        window_params = {"type": "none", "horizon": horizon, "renormalized": False}

    # Default omega grid is dense (8 points per time sample, capped):
    # the old <=1024-point grid to Nyquist left only 1-14 points inside
    # the G-K5 >5%-of-peak mask, weakening the gate evidence (T013
    # review P2-5). Range (0..Nyquist) and definition are unchanged.
    n_omega = options.n_omega or min(max(8 * time.size, 1024), 8192)
    if n_omega < 2:
        raise ValueError("n_omega must be >= 2")
    omega_max = np.pi / dt  # Nyquist angular frequency
    omega = np.linspace(0.0, omega_max, n_omega)
    weights = np.full(time.size, dt)
    weights[0] *= 0.5
    weights[-1] *= 0.5
    weighted = weights * values
    spectrum = np.empty(n_omega)
    for start in range(0, n_omega, _OMEGA_BLOCK):
        block = omega[start : start + _OMEGA_BLOCK]
        spectrum[start : start + _OMEGA_BLOCK] = 2.0 * (
            np.cos(np.outer(block, time - time[0])) @ weighted
        )
    return Spectrum(
        omega=omega,
        spectrum=spectrum,
        frequency_unit=f"rad/{time_unit}",
        window=options.window,
        status=Status.FINITE_HORIZON,
        delta_omega=float(omega[1] - omega[0]),
        horizon=horizon,
        window_params=window_params,
        time_unit=time_unit,
        input_sha256=input_sha256,
        synthetic=synthetic,
    )
