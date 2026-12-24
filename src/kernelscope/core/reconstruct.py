"""Long-time correlation reconstruction (BOOK 5.8, FR08).

Only a gate-passing (``EXTRAPOLATION_ALLOWED``) kernel may be
reconstructed; any rejected decision raises ``ValueError`` so the gate
cannot be bypassed through this API. The estimated kernel is smoothly
truncated to finite support: the gate has already confirmed decay to
<=5% envelope by 80% of the window with <=5% tail RMS, so the support is
the full observation window ``T_K = t_max`` and a cosine taper over the
final 10% of the window brings the kernel smoothly to zero at ``T_K``.
No unobserved long tail is fitted.

Forward solver: fixed-step BDF2 time stepping (BDF1 for the first step)
with trapezoid convolution,

    C'(t) = -int_0^{min(t, T_K)} K(s) C(t-s) ds,   C(0) = 1,

on the observation grid spacing. The j=0 trapezoid term 0.5*dt*K(0)*C_n
is implicit and solved exactly at each step. Non-finite values or
|C| > DIVERGENCE_BOUND yield ``RECONSTRUCTION_FAILED`` with the curve
truncated before the offending point; no success conclusion is emitted.

Horizon factors are restricted to 2x / 3x / 5x (BOOK 5.8, 6.5); anything
else, in particular >5x, raises ``ValueError``.
"""

from __future__ import annotations

import numpy as np

from kernelscope.core.types import DecayDecision, KernelEstimate, Reconstruction, Status

ALLOWED_HORIZON_FACTORS = (2, 3, 5)
TAPER_FRACTION = 0.10  # cosine taper over the final 10% of the window
DIVERGENCE_BOUND = 10.0  # |C| beyond this (C(0)=1) is numerical divergence


def truncate_kernel(time: np.ndarray, kernel: np.ndarray) -> tuple[np.ndarray, float, float]:
    """Cosine-taper the kernel to zero at t_max.

    Returns (truncated kernel, taper start time, support time T_K).
    Values before the taper start are unchanged.
    """
    time = np.asarray(time, dtype=np.float64)
    kernel = np.asarray(kernel, dtype=np.float64)
    t_max = float(time[-1])
    taper_start = (1.0 - TAPER_FRACTION) * t_max
    truncated = kernel.copy()
    mask = time > taper_start
    if np.any(mask):
        phase = np.pi * (time[mask] - taper_start) / (t_max - taper_start)
        truncated[mask] = kernel[mask] * 0.5 * (1.0 + np.cos(phase))
    truncated[-1] = 0.0
    return truncated, taper_start, t_max


def reconstruct_correlation(
    estimate: KernelEstimate,
    decision: DecayDecision,
    horizon_factor: float = 3,
) -> Reconstruction:
    """Reconstruct C(t) to ``horizon_factor`` x the observation window."""
    if horizon_factor not in ALLOWED_HORIZON_FACTORS:
        raise ValueError(
            f"horizon_factor={horizon_factor!r} not in {ALLOWED_HORIZON_FACTORS} "
            "(BOOK 5.8: default 3x, maximum 5x)"
        )
    if not decision.allowed or decision.status is not Status.EXTRAPOLATION_ALLOWED:
        raise ValueError(
            f"reconstruction refused: gate status is {decision.status.value}, "
            "only EXTRAPOLATION_ALLOWED kernels may be extrapolated"
        )
    time = np.asarray(estimate.time, dtype=np.float64)
    kernel = np.asarray(estimate.kernel, dtype=np.float64)
    if time.size < 2 or kernel.shape != time.shape or not np.all(np.isfinite(kernel)):
        raise ValueError("kernel estimate must be finite and match the time grid")
    dt = float(time[1] - time[0])
    t_max = float(time[-1])
    n_kernel = time.size - 1  # kernel samples K_0..K_{n_kernel}, T_K = t_max
    kernel_truncated, taper_start, support = truncate_kernel(time, kernel)

    n_out = int(round(horizon_factor * n_kernel)) + 1
    t_out = dt * np.arange(n_out)
    corr = np.zeros(n_out)
    corr[0] = 1.0
    k0_term = 0.5 * dt * kernel_truncated[0]
    failed_at: int | None = None
    for n in range(1, n_out):
        m = min(n, n_kernel)
        # Trapezoid convolution terms not involving C_n:
        # dt * (sum_{j=1}^{m-1} K_j C_{n-j} + 0.5 K_m C_{n-m})
        known = 0.5 * kernel_truncated[m] * corr[n - m]
        if m >= 2:
            known += float(kernel_truncated[1:m] @ corr[n - 1 : n - m : -1])
        integral_known = dt * known
        if n == 1:  # BDF1 first step
            corr[n] = (corr[0] / dt - integral_known) / (1.0 / dt + k0_term)
        else:  # BDF2: (3 C_n - 4 C_{n-1} + C_{n-2}) / (2 dt) = -I_n
            corr[n] = ((4.0 * corr[n - 1] - corr[n - 2]) / (2.0 * dt) - integral_known) / (
                3.0 / (2.0 * dt) + k0_term
            )
        if not np.isfinite(corr[n]) or abs(corr[n]) > DIVERGENCE_BOUND:
            failed_at = n
            break

    if failed_at is not None:
        t_out = t_out[:failed_at]
        corr = corr[:failed_at]
        status = Status.RECONSTRUCTION_FAILED
    else:
        status = Status.EXTRAPOLATION_ALLOWED
    return Reconstruction(
        time=t_out,
        correlation=corr,
        horizon_factor=float(horizon_factor),
        status=status,
        dt=dt,
        observed_until=t_max,
        kernel_support_time=support,
        taper_start_time=taper_start,
        end_amplitude=float(abs(corr[-1])) if corr.size else None,
        kernel_time=time.copy(),
        kernel_truncated=kernel_truncated,
        input_sha256=estimate.input_sha256,
        synthetic=estimate.synthetic,
    )
