"""Numerical diagnostics for kernel estimates (BOOK 5.6-5.7, FR05-FR07).

Pure functions: column-normalized condition number / effective rank,
rolling RMS envelope of the estimated kernel, tail RMS ratio, sustained
below-threshold time and last-half log-envelope slope. The gate decision
itself lives in ``core/decay.py``; thresholds are frozen in
``DiagnosticsOptions`` (BOOK 5.5-5.7) and are not tuned here.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from kernelscope.core.types import DiagnosticsOptions

# Envelope values below this fraction of the maximum envelope are floored
# before the log-slope fit, so a kernel that decays to numerical zero does
# not produce an arbitrarily steep (but still negative) slope.
SLOPE_FLOOR_FRACTION = 1e-6


def column_normalized_condition(
    matrix: np.ndarray,
) -> tuple[float, np.ndarray, int]:
    """2-norm condition number, singular values and effective rank.

    Columns are scaled to unit norm first (BOOK 5.6), matching the
    convention used by the inversion.
    """
    matrix = np.asarray(matrix, dtype=np.float64)
    scales = np.linalg.norm(matrix, axis=0)
    scales = np.where(scales > 0, scales, 1.0)
    singular = np.linalg.svd(matrix / scales, compute_uv=False)
    return (
        condition_from_singular_values(singular, matrix.shape),
        singular,
        effective_rank(singular, matrix.shape),
    )


def condition_from_singular_values(singular: np.ndarray, shape: tuple[int, int]) -> float:
    if singular.size == 0 or singular[-1] <= 0:
        return float("inf")
    return float(singular[0] / singular[-1])


def effective_rank(singular: np.ndarray, shape: tuple[int, int]) -> int:
    """Number of singular values above max(shape) * eps * sigma_max."""
    if singular.size == 0 or singular[0] <= 0:
        return 0
    tol = max(shape) * np.finfo(float).eps * singular[0]
    return int(np.sum(singular > tol))


def envelope_window(n_points: int, options: DiagnosticsOptions) -> int:
    """Rolling RMS window: 10% of the sample count, at least 5 (BOOK 5.7)."""
    return max(options.envelope_min_window, int(round(options.envelope_window_fraction * n_points)))


def rolling_rms_envelope(kernel: np.ndarray, window: int) -> np.ndarray:
    """Centered rolling RMS envelope E(t) of the kernel.

    The window is centered on each sample and shifted whole at the
    edges (never clipped), so E[i] is always the RMS of K over exactly
    ``window`` samples (or n, if smaller). Using the
    envelope (not |K|) prevents a single zero crossing of an oscillatory
    kernel from looking like decay (BOOK 5.7).
    """
    kernel = np.asarray(kernel, dtype=np.float64)
    n = kernel.size
    if window < 1:
        raise ValueError("envelope window must be >= 1")
    window = min(window, n)
    cumsum = np.concatenate([[0.0], np.cumsum(kernel * kernel)])
    index = np.arange(n)
    lo = np.maximum(0, index - window // 2)
    hi = np.minimum(n, lo + window)
    lo = np.maximum(0, hi - window)
    return np.sqrt((cumsum[hi] - cumsum[lo]) / (hi - lo))


@dataclass
class DecayMetrics:
    """Measured decay quantities for one kernel estimate (no thresholds)."""

    envelope: np.ndarray
    window: int
    max_envelope: float
    threshold: float  # tail_threshold * max_envelope
    tail_ratio: float  # RMS of last tail_fraction of K / max_envelope
    decay_time: float | None  # first time envelope stays <= threshold
    tail_slope: float  # log-envelope linear slope over the last half


def decay_metrics(
    time: np.ndarray, kernel: np.ndarray, options: DiagnosticsOptions
) -> DecayMetrics:
    time = np.asarray(time, dtype=np.float64)
    kernel = np.asarray(kernel, dtype=np.float64)
    window = envelope_window(kernel.size, options)
    envelope = rolling_rms_envelope(kernel, window)
    max_envelope = float(np.max(envelope)) if envelope.size else 0.0
    threshold = options.tail_threshold * max_envelope

    n = kernel.size
    tail_start = int(np.ceil((1.0 - options.tail_fraction) * n))
    tail = kernel[tail_start:]
    tail_rms = float(np.sqrt(np.mean(tail * tail))) if tail.size else float("inf")
    tail_ratio = tail_rms / max_envelope if max_envelope > 0 else float("inf")

    decay_time: float | None = None
    if max_envelope > 0 and envelope[-1] <= threshold:
        i = n - 1
        while i > 0 and envelope[i - 1] <= threshold:
            i -= 1
        decay_time = float(time[i])

    half = n // 2
    if max_envelope > 0 and n - half >= 2:
        floored = np.maximum(envelope[half:], SLOPE_FLOOR_FRACTION * max_envelope)
        tail_slope = float(np.polyfit(time[half:], np.log(floored), 1)[0])
    else:
        tail_slope = float("nan")

    return DecayMetrics(
        envelope=envelope,
        window=window,
        max_envelope=max_envelope,
        threshold=threshold,
        tail_ratio=float(tail_ratio),
        decay_time=decay_time,
        tail_slope=tail_slope,
    )
