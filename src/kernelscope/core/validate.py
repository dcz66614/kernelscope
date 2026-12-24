"""Input validation and physical-assumption gate (BOOK 5.1, FR02/FR03)."""

from __future__ import annotations

import numpy as np

from kernelscope.core.types import (
    CORRELATION_KIND,
    MAX_POINTS,
    MIN_POINTS,
    CorrelationInput,
    Status,
    ValidationReport,
)

# C(0) tolerance for "normalized" inputs. Larger deviations are rejected, never
# silently rescaled (BOOK 6.2: any renormalization needs explicit user confirm).
C0_TOLERANCE = 1e-2
# Relative tolerance on grid spacing for the uniform-grid requirement.
UNIFORM_RTOL = 1e-5


def validate_correlation(
    data: CorrelationInput,
    *,
    c0_tolerance: float = C0_TOLERANCE,
    uniform_rtol: float = UNIFORM_RTOL,
) -> ValidationReport:
    """Validate a correlation input; deterministic status, no silent fixes."""
    issues: list[str] = []
    t = data.time
    c = data.correlation
    n = int(t.size) if t.ndim == 1 else 0
    dt: float | None = None
    t_max: float | None = None
    c0: float | None = None

    if t.ndim != 1 or c.ndim != 1:
        issues.append("time and correlation must be 1-D arrays")
    elif t.size != c.size:
        issues.append(f"time/correlation length mismatch: {t.size} vs {c.size}")
    else:
        if not (MIN_POINTS <= n <= MAX_POINTS):
            issues.append(f"n_points={n} outside [{MIN_POINTS}, {MAX_POINTS}]")
        if n >= 1:
            c0 = float(c[0])
            t_max = float(t[-1])
        if not np.all(np.isfinite(t)):
            issues.append("time contains NaN/Inf")
        if not np.all(np.isfinite(c)):
            issues.append("correlation contains NaN/Inf")
        if n >= 2 and np.all(np.isfinite(t)):
            diffs = np.diff(t)
            if np.any(diffs <= 0):
                issues.append("time is not strictly increasing")
            else:
                dt = float(np.mean(diffs))
                if np.max(np.abs(diffs - dt)) > uniform_rtol * dt + 1e-12:
                    issues.append("time grid is not uniform")
                if abs(float(t[0])) > uniform_rtol * dt + 1e-12:
                    issues.append("time grid must start at 0")
        if c0 is not None and np.isfinite(c0) and abs(c0 - 1.0) > c0_tolerance:
            issues.append(f"C(0)={c0:.6g} not within {c0_tolerance:g} of 1 (not normalized)")

    if data.correlation_kind != CORRELATION_KIND:
        issues.append(
            f"correlation_kind={data.correlation_kind!r} != {CORRELATION_KIND!r}; "
            "cross-correlations and non-equilibrium inputs are unsupported"
        )
    if not data.normalized:
        issues.append("input declares normalized=false; C(0)=1 normalization is required")
    if not data.time_unit:
        issues.append("time_unit must be declared")

    if issues:
        status = Status.INPUT_INVALID
    elif not data.assumption_confirmed:
        status = Status.MODEL_ASSUMPTION_UNCONFIRMED
        issues.append(
            "equilibrium-autocorrelation assumptions (real scalar, C(0)=1, C'(0)=0) "
            "not confirmed; extrapolation is blocked"
        )
    else:
        status = Status.READY

    return ValidationReport(
        status=status,
        ok=status is Status.READY,
        issues=tuple(issues),
        n_points=n,
        dt=dt,
        t_max=t_max,
        c0=c0,
        input_sha256=data.input_sha256,
        synthetic=data.synthetic,
    )
