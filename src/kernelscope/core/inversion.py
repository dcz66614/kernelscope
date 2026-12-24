"""Tikhonov (D2) memory-kernel inversion with GCV selection (BOOK 5.5-5.6, FR05/FR06).

Solves min_a ||X a - b||^2 + lambda^2 ||D2 a||^2 over B-spline coefficients,
as frozen in BOOK 5.5 / SPEC 1.1, with X = A B from the integrated Volterra
operator. Columns of X are scaled to unit norm before solving; with the
spec-faithful penalty exponent q = 1 the penalty in scaled coordinates is
(D2 / s) a_scaled = D2 a, so the minimizer is unchanged by the scaling.
The reported condition number and effective rank are for the
column-normalized design matrix (BOOK 5.6).

Lambda is chosen from 31 log-spaced candidates (1e-10..1e3, BOOK 5.5)
by minimizing robust GCV, GCV_alpha = (RSS/N) / (1 - alpha*tr(H)/N)^2
with alpha = 1.4 (ADR-009). Plain GCV (alpha = 1) under-smooths
catastrophically on this operator (tuning-set max kernel error 98%,
ADR-008) because the noise also enters the operator through H, so the
iid-noise assumption behind plain GCV does not hold; inflating the
effective degrees of freedom by alpha is the standard remedy (Kim & Gu
2004; Wood 2006, mgcv gamma = 1.4). The penalty (||D2 a||, q = 1), the
31-point grid and the minimum-selection / 1.05x-neighbourhood structure
are the BOOK 5.5 originals; alpha was recorded in ADR-009 and is
ratified in SPEC 1.1 (ADR-010) after final review R1 held it was not
a mere PLAN 14.2 grid detail. The continuous penalty
int (K'')^2 dt was implemented and evaluated under SPEC 1.1 and
rejected on tuning/validation evidence (worse oracle bound);
production retains D2. Each lambda is solved by QR of the stacked
system [Xs; lambda*P] (SPEC 1.1), never by explicit normal-equation
inversion, so the design condition number is not squared.
The column-scale penalty variant q = 1.1 (ADR-005) remains reverted:
penalty_scale_exponent != 1 and gcv_alpha != 1.4 are rejected here
rather than silently selectable. Knot placement (ADR-001/004/009,
minimum interior gap 0.010 * t_max) is retained as a
basis-construction detail recorded in SPEC 1.1.
"""

from __future__ import annotations

import time as time_module

import numpy as np

from kernelscope.core.basis import bspline_basis, make_knots, second_difference_matrix
from kernelscope.core.types import (
    ALLOWED_BASIS_COUNTS,
    InversionOptions,
    KernelEstimate,
    Status,
    VolterraSystem,
)
from kernelscope.core.volterra import design_matrix


def invert_memory_kernel(
    system: VolterraSystem, options: InversionOptions | None = None
) -> KernelEstimate:
    options = options or InversionOptions()
    if options.n_basis not in ALLOWED_BASIS_COUNTS:
        raise ValueError(
            f"n_basis={options.n_basis} not in allowed {ALLOWED_BASIS_COUNTS} (BOOK 5.4)"
        )
    if options.gcv_alpha != 1.4:
        raise ValueError(
            f"gcv_alpha={options.gcv_alpha} != 1.4: robust-GCV alpha is "
            "ratified in SPEC 1.1 (ADR-010), not a tunable API parameter"
        )
    if options.penalty_scale_exponent != 1.0:
        raise ValueError(
            f"penalty_scale_exponent={options.penalty_scale_exponent} != 1: "
            "BOOK 5.5 freezes the ||D2 a|| penalty; q != 1 (incl. the "
            "reverted q=1.1 variant) is not adopted under SPEC 1.1 / "
            "ADR-010"
        )
    if options.n_lambda != 31 or isinstance(options.n_lambda, bool):
        raise ValueError(
            f"n_lambda={options.n_lambda!r} != 31: BOOK 5.5 freezes 31 "
            "log-spaced lambda candidates"
        )
    if options.sensitivity_factor != 1.05:
        raise ValueError(
            f"sensitivity_factor={options.sensitivity_factor} != 1.05: "
            "BOOK 5.5 freezes the 1.05x GCV neighbourhood"
        )
    # BOOK 5.5 freezes the 31-point log lambda grid range 1e-10..1e3;
    # narrowing it via options could truncate the 1.05x sensitivity
    # neighbourhood (T014 re-review P3-1), so any deviation is rejected
    # like n_lambda / gcv_alpha / penalty_scale_exponent above.
    if options.lambda_min != 1e-10 or options.lambda_max != 1e3:
        raise ValueError(
            f"lambda grid range [{options.lambda_min}, {options.lambda_max}] "
            "!= [1e-10, 1e3]: BOOK 5.5 freezes the 31-point log lambda "
            "grid range; it is not a tunable API parameter"
        )
    start = time_module.perf_counter()
    m = options.n_basis
    lambda_grid = np.logspace(
        np.log10(options.lambda_min), np.log10(options.lambda_max), options.n_lambda
    )
    # Non-finite input must yield INVERSION_FAILED, not a LinAlgError from
    # the SVD (T013 review P2-2). The import path rejects NaN earlier, but
    # direct core callers get a status, not a crash.
    if not (
        np.all(np.isfinite(system.time))
        and np.all(np.isfinite(system.rhs))
        and np.all(np.isfinite(system.convolution))
    ):
        t_max = float(system.time[-1]) if system.time.size else 0.0
        knots = (
            make_knots(t_max, m, dt=system.dt)
            if np.isfinite(t_max) and t_max > 0
            else np.zeros(m + 4)
        )
        return _failed_estimate(
            system, knots, m, lambda_grid, float("inf"), 0, np.zeros(m)
        )
    knots = make_knots(float(system.time[-1]), m, dt=system.dt)
    basis = bspline_basis(system.time, knots, m)
    x = design_matrix(system, basis)
    b = system.rhs
    n = b.size

    scales = np.linalg.norm(x, axis=0)
    scales = np.where(scales > 0, scales, 1.0)
    xs = x / scales
    d2 = second_difference_matrix(m)
    # Penalty in scaled coordinates: (D2 / s) a_scaled = D2 a (q = 1, BOOK 5.5).
    penalty = d2 / scales**options.penalty_scale_exponent

    try:
        u_mat, singular, vt_mat = np.linalg.svd(xs, full_matrices=False)
    except np.linalg.LinAlgError:
        return _failed_estimate(
            system, knots, m, lambda_grid, float("inf"), 0, np.zeros(m)
        )
    smax = singular[0] if singular.size else 0.0
    smin = singular[-1] if singular.size else 0.0
    condition = float(smax / smin) if smin > 0 else float("inf")
    rank_tol = max(xs.shape) * np.finfo(float).eps * smax
    effective_rank = int(np.sum(singular > rank_tol))

    gcv_values = np.full(options.n_lambda, np.inf)
    kernels: list[np.ndarray] = []
    coefficients: list[np.ndarray] = []
    residuals: list[float] = []
    try:
        # SVD pre-transform (SPEC 1.1): with Xs = U S Vt and
        # a_scaled = V y, each lambda solves the small stacked system
        # [S; lam*P V] y = [U^T b; 0] by QR -- mathematically the
        # stacked [Xs; lam*P] QR, without forming normal equations
        # (no condition-number squaring) and without 31 large QRs.
        penalty_v = penalty @ vt_mat.T
        ut_b = u_mat.T @ b
        for i, lam in enumerate(lambda_grid):
            stacked = np.vstack([np.diag(singular), lam * penalty_v])
            q_mat, r_mat = np.linalg.qr(stacked)
            rhs = np.concatenate([ut_b, np.zeros(penalty.shape[0])])
            y = np.linalg.solve(r_mat, q_mat.T @ rhs)
            a_scaled = vt_mat.T @ y
            resid = b - xs @ a_scaled
            # tr(H) = ||Q_top||_F^2 in the transformed coordinates.
            trace_hat = float(np.sum(q_mat[: singular.size] ** 2))
            denom = 1.0 - options.gcv_alpha * trace_hat / n
            if denom > 0:
                gcv_values[i] = (float(resid @ resid) / n) / denom**2
            coeff = a_scaled / scales
            coefficients.append(coeff)
            kernels.append(basis @ coeff)
            residuals.append(float(np.linalg.norm(resid)))
    except np.linalg.LinAlgError:
        return _failed_estimate(system, knots, m, lambda_grid, condition, effective_rank, singular)

    best = int(np.argmin(gcv_values))
    if not np.isfinite(gcv_values[best]) or not np.all(np.isfinite(kernels[best])):
        return _failed_estimate(system, knots, m, lambda_grid, condition, effective_rank, singular)

    # Near-optimal sensitivity (BOOK 5.5): kernels whose GCV is within
    # sensitivity_factor of the minimum, max relative difference to selected.
    neighbourhood = [
        i
        for i in range(options.n_lambda)
        if gcv_values[i] <= options.sensitivity_factor * gcv_values[best]
    ]
    selected_kernel = kernels[best]
    neighbourhood_kernels = np.array([kernels[i] for i in neighbourhood])
    denom_norm = float(np.linalg.norm(selected_kernel))
    sensitivity = 0.0
    for i in neighbourhood:
        diff = float(np.linalg.norm(kernels[i] - selected_kernel))
        sensitivity = max(sensitivity, diff / denom_norm if denom_norm > 0 else diff)

    return KernelEstimate(
        time=system.time.copy(),
        kernel=selected_kernel,
        coefficients=coefficients[best],
        knots=knots,
        n_basis=m,
        lambda_selected=float(lambda_grid[best]),
        lambda_grid=lambda_grid,
        gcv_values=gcv_values,
        condition_number=condition,
        effective_rank=effective_rank,
        singular_values=singular,
        residual_norm=residuals[best],
        residual_rms=residuals[best] / np.sqrt(n),
        sensitivity_diff=float(sensitivity),
        sensitivity_lambdas=tuple(float(lambda_grid[i]) for i in neighbourhood),
        sensitivity_kernel_low=neighbourhood_kernels.min(axis=0),
        sensitivity_kernel_high=neighbourhood_kernels.max(axis=0),
        status=Status.READY,
        input_sha256=system.input_sha256,
        synthetic=system.synthetic,
        solve_seconds=time_module.perf_counter() - start,
    )


def _failed_estimate(system, knots, m, lambda_grid, condition, effective_rank, singular):
    return KernelEstimate(
        time=system.time.copy(),
        kernel=np.zeros_like(system.time),
        coefficients=np.zeros(m),
        knots=knots,
        n_basis=m,
        lambda_selected=float("nan"),
        lambda_grid=lambda_grid,
        gcv_values=np.full(lambda_grid.size, np.inf),
        condition_number=condition,
        effective_rank=effective_rank,
        singular_values=singular,
        residual_norm=float("inf"),
        residual_rms=float("inf"),
        sensitivity_diff=float("inf"),
        status=Status.INVERSION_FAILED,
        input_sha256=system.input_sha256,
        synthetic=system.synthetic,
    )


def relative_kernel_error(estimated: np.ndarray, true: np.ndarray) -> float:
    """||K_est - K_true||_2 / ||K_true||_2 (BOOK 12)."""
    denom = float(np.linalg.norm(true))
    if denom == 0:
        return float(np.linalg.norm(estimated - true))
    return float(np.linalg.norm(estimated - true) / denom)
