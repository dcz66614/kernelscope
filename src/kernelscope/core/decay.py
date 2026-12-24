"""Decay / extrapolation gate (BOOK 5.5-5.7, FR06/FR07).

``diagnose_kernel`` evaluates the five frozen gate conditions plus the
input/residual sanity check, each with its measured value, and returns a
``DecayDecision``. Any failure rejects extrapolation; uncertainty always
defaults to rejection (PLAN T007). Thresholds come from
``DiagnosticsOptions`` and are the BOOK 5.5-5.7 values:

1. tail_rms:       RMS of the last 20% of K <= 5% of the max envelope
2. decay_deadline: envelope first stays <= 5% of max no later than 80%
                   of the observation window
3. tail_slope:     last-half log-envelope slope < 0
4. sensitivity:    GCV-neighbourhood kernel difference <= 10%
5. condition:      column-normalized condition number <= 1e8
6. input_residual: input validation passed and residual RMS within the
                   sanity bound (BOOK 5.7 item 5)

The physical-assumption gate (BOOK 5.1 item 6) is enforced here, not
only in the UI: omitting ``validation`` defaults to rejection with
MODEL_ASSUMPTION_UNCONFIRMED, never to EXTRAPOLATION_ALLOWED (T013
review P1-3). Callers must pass the ValidationReport from
validate_correlation to have any chance of allowance.

Status precedence when several checks fail: input validation status,
then INVERSION_FAILED (failed/non-finite estimate or gross residual),
REJECT_ILL_CONDITIONED, REJECT_REGULARIZATION_UNSTABLE, and finally
REJECT_KERNEL_NOT_DECAYED. All check outcomes are always reported,
regardless of which status wins.
"""

from __future__ import annotations

import numpy as np

from kernelscope.core.diagnostics import decay_metrics
from kernelscope.core.types import (
    DecayDecision,
    DiagnosticsOptions,
    KernelEstimate,
    Status,
    ValidationReport,
)

CHECK_KEYS = (
    "tail_rms",
    "decay_deadline",
    "tail_slope",
    "sensitivity",
    "condition",
    "input_residual",
)


def _validate_diagnostics_options(options: DiagnosticsOptions) -> None:
    """Frozen BOOK 5.5-5.7 thresholds may be tightened, never relaxed.

    Options exist for tests/diagnostics; a caller must not be able to
    turn a rejection into an allowance by widening a limit through the
    API (T013 review P2-3). Structural parameters (envelope window)
    must equal the frozen values.
    """
    limits = [
        ("condition_limit", options.condition_limit, 1e8),
        ("sensitivity_limit", options.sensitivity_limit, 0.10),
        ("tail_threshold", options.tail_threshold, 0.05),
        ("decay_deadline_fraction", options.decay_deadline_fraction, 0.80),
        ("residual_rms_limit", options.residual_rms_limit, 0.02),
    ]
    for name, value, frozen in limits:
        if not np.isfinite(value) or value < 0 or value > frozen:
            raise ValueError(
                f"{name}={value} relaxes the frozen BOOK limit {frozen:g}; "
                "options may only tighten gate thresholds"
            )
    if not (0.20 <= options.tail_fraction <= 1.0):
        raise ValueError(
            f"tail_fraction={options.tail_fraction} relaxes the frozen "
            "last-20% tail window (BOOK 5.7)"
        )
    if options.envelope_window_fraction != 0.10 or options.envelope_min_window != 5:
        raise ValueError(
            "envelope window is frozen at 10% of samples, at least 5 "
            "points (BOOK 5.7)"
        )


def _finite_or_none(value: float) -> float | None:
    return float(value) if np.isfinite(value) else None


def diagnose_kernel(
    estimate: KernelEstimate,
    options: DiagnosticsOptions | None = None,
    *,
    validation: ValidationReport | None = None,
) -> DecayDecision:
    """Apply the frozen decay gate to a kernel estimate."""
    options = options or DiagnosticsOptions()
    _validate_diagnostics_options(options)
    time = np.asarray(estimate.time, dtype=np.float64)
    kernel = np.asarray(estimate.kernel, dtype=np.float64)
    t_max = float(time[-1]) if time.size else 0.0

    thresholds = {
        "tail_rms": options.tail_threshold,
        "decay_deadline": options.decay_deadline_fraction * t_max,
        "tail_slope": 0.0,
        "sensitivity": options.sensitivity_limit,
        "condition": options.condition_limit,
        "input_residual": options.residual_rms_limit,
    }

    estimate_ok = (
        estimate.status is Status.READY
        and kernel.size >= 2
        and time.size == kernel.size
        and bool(np.all(np.isfinite(kernel)))
        and bool(np.all(np.isfinite(time)))
    )
    input_ok = validation is not None and validation.ok
    residual_ok = bool(np.isfinite(estimate.residual_rms)) and (
        estimate.residual_rms <= options.residual_rms_limit
    )

    if estimate_ok:
        metrics = decay_metrics(time, kernel, options)
        envelope: np.ndarray | None = metrics.envelope
        window: int | None = metrics.window
        max_envelope: float | None = metrics.max_envelope
        tail_ratio: float | None = _finite_or_none(metrics.tail_ratio)
        decay_time = metrics.decay_time
        tail_slope: float | None = _finite_or_none(metrics.tail_slope)
        checks = {
            "tail_rms": bool(metrics.tail_ratio <= options.tail_threshold),
            "decay_deadline": bool(
                decay_time is not None and decay_time <= options.decay_deadline_fraction * t_max
            ),
            "tail_slope": bool(np.isfinite(metrics.tail_slope) and metrics.tail_slope < 0.0),
            "sensitivity": bool(
                np.isfinite(estimate.sensitivity_diff)
                and estimate.sensitivity_diff <= options.sensitivity_limit
            ),
            "condition": bool(
                np.isfinite(estimate.condition_number)
                and estimate.condition_number <= options.condition_limit
            ),
            "input_residual": bool(input_ok and residual_ok),
        }
    else:
        envelope = None
        window = None
        max_envelope = None
        tail_ratio = None
        decay_time = None
        tail_slope = None
        checks = {key: False for key in CHECK_KEYS}
        checks["input_residual"] = bool(input_ok and residual_ok)

    check_values: dict[str, float | None] = {
        "tail_rms": tail_ratio,
        "decay_deadline": decay_time,
        "tail_slope": tail_slope,
        "sensitivity": _finite_or_none(estimate.sensitivity_diff),
        "condition": _finite_or_none(estimate.condition_number),
        "input_residual": _finite_or_none(estimate.residual_rms),
    }

    reasons = _reasons(checks, check_values, thresholds, options, t_max, validation, estimate)

    if validation is None:
        status = Status.MODEL_ASSUMPTION_UNCONFIRMED
    elif not validation.ok:
        status = validation.status
    elif not estimate_ok or not residual_ok:
        status = Status.INVERSION_FAILED
    elif not checks["condition"]:
        status = Status.REJECT_ILL_CONDITIONED
    elif not checks["sensitivity"]:
        status = Status.REJECT_REGULARIZATION_UNSTABLE
    elif not (checks["tail_rms"] and checks["decay_deadline"] and checks["tail_slope"]):
        status = Status.REJECT_KERNEL_NOT_DECAYED
    elif not checks["input_residual"]:
        status = Status.REJECT_KERNEL_NOT_DECAYED
    else:
        status = Status.EXTRAPOLATION_ALLOWED

    return DecayDecision(
        status=status,
        allowed=status is Status.EXTRAPOLATION_ALLOWED,
        checks=checks,
        reasons=tuple(reasons),
        tail_ratio=tail_ratio,
        decay_time=decay_time,
        tail_slope=tail_slope,
        envelope=envelope,
        condition_number=_finite_or_none(estimate.condition_number),
        sensitivity_diff=_finite_or_none(estimate.sensitivity_diff),
        check_values=check_values,
        thresholds=thresholds,
        envelope_window=window,
        max_envelope=max_envelope,
        residual_rms=_finite_or_none(estimate.residual_rms),
        effective_rank=estimate.effective_rank,
        input_sha256=estimate.input_sha256,
        synthetic=estimate.synthetic,
    )


def _reasons(checks, values, thresholds, options, t_max, validation, estimate) -> list[str]:
    def verdict(key: str) -> str:
        return "PASS" if checks[key] else "FAIL"

    def fmt(value: float | None, spec: str = ".4g") -> str:
        return "n/a" if value is None else format(value, spec)

    reasons = [
        f"tail_rms {verdict('tail_rms')}: last {options.tail_fraction:.0%} RMS ratio "
        f"{fmt(values['tail_rms'], '.4%')} vs limit {options.tail_threshold:.0%} "
        "of max envelope",
        f"decay_deadline {verdict('decay_deadline')}: sustained-below-"
        f"{options.tail_threshold:.0%} from t={fmt(values['decay_deadline'])} "
        f"vs deadline {thresholds['decay_deadline']:.4g} "
        f"({options.decay_deadline_fraction:.0%} of window {t_max:.4g})",
        f"tail_slope {verdict('tail_slope')}: last-half log-envelope slope "
        f"{fmt(values['tail_slope'])} vs < 0",
        f"sensitivity {verdict('sensitivity')}: GCV-neighbourhood kernel diff "
        f"{fmt(values['sensitivity'], '.4%')} vs limit {options.sensitivity_limit:.0%}",
        f"condition {verdict('condition')}: cond={fmt(values['condition'], '.4g')} "
        f"vs limit {options.condition_limit:.4g}",
        f"input_residual {verdict('input_residual')}: residual RMS "
        f"{fmt(values['input_residual'], '.4g')} vs sanity bound "
        f"{options.residual_rms_limit:.4g}",
    ]
    if validation is None:
        reasons.append(
            "input validation: MODEL_ASSUMPTION_UNCONFIRMED: no "
            "ValidationReport supplied; physical assumptions are "
            "unconfirmed and extrapolation is blocked (BOOK 5.1)"
        )
    elif not validation.ok:
        reasons.append(
            f"input validation: {validation.status.value}: {'; '.join(validation.issues)}"
        )
    if estimate.status is not Status.READY:
        reasons.append(f"inversion status: {estimate.status.value}")
    return reasons
