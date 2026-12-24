"""Core dataclasses and status enum (PROJECT_BOOK section 8, PLAN section 4).

Frozen by T002. Later changes require an ADR.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from enum import StrEnum

import numpy as np

from kernelscope import ALGORITHM_VERSION

CORRELATION_KIND = "equilibrium_autocorrelation"
INPUT_SCHEMA = "kernelscope.correlation/v1"
ANALYSIS_SCHEMA = "kernelscope.analysis/v1"

MIN_POINTS = 64
MAX_POINTS = 4096
ALLOWED_BASIS_COUNTS = (12, 24, 32, 48)
DEFAULT_BASIS_COUNT = 24


class Status(StrEnum):
    """Final-state enum: PROJECT_BOOK section 8.3 plus READY."""

    READY = "READY"
    INPUT_INVALID = "INPUT_INVALID"
    MODEL_ASSUMPTION_UNCONFIRMED = "MODEL_ASSUMPTION_UNCONFIRMED"
    INVERSION_FAILED = "INVERSION_FAILED"
    REJECT_ILL_CONDITIONED = "REJECT_ILL_CONDITIONED"
    REJECT_REGULARIZATION_UNSTABLE = "REJECT_REGULARIZATION_UNSTABLE"
    REJECT_KERNEL_NOT_DECAYED = "REJECT_KERNEL_NOT_DECAYED"
    EXTRAPOLATION_ALLOWED = "EXTRAPOLATION_ALLOWED"
    RECONSTRUCTION_FAILED = "RECONSTRUCTION_FAILED"
    FINITE_HORIZON = "FINITE_HORIZON"


def as_real_float_array(values, name: str) -> np.ndarray:
    """Convert to float64, rejecting complex/non-numeric input (BOOK 5.1.1).

    np.array(..., dtype=float64) silently discards imaginary parts with
    only a ComplexWarning; a real scalar autocorrelation is required, so
    complex input is an error, never a truncation (T013 review P2-1).
    """
    arr = np.asarray(values)
    if np.iscomplexobj(arr):
        raise ValueError(f"{name} must be real-valued; complex input is not supported")
    if arr.dtype.kind not in "fiu":
        raise ValueError(f"{name} must be a real numeric array, got dtype {arr.dtype}")
    return np.array(arr, dtype=np.float64)


def compute_input_sha256(time: np.ndarray, correlation: np.ndarray, kind: str, unit: str) -> str:
    h = hashlib.sha256()
    h.update(np.ascontiguousarray(time, dtype=np.float64).tobytes())
    h.update(np.ascontiguousarray(correlation, dtype=np.float64).tobytes())
    h.update(kind.encode("utf-8"))
    h.update(unit.encode("utf-8"))
    return h.hexdigest()


@dataclass
class CorrelationInput:
    """Single-channel normalized equilibrium autocorrelation input (PLAN 4.1)."""

    time: np.ndarray
    correlation: np.ndarray
    time_unit: str = "ps"
    correlation_kind: str = CORRELATION_KIND
    normalized: bool = True
    synthetic: bool = False
    seed: int | None = None
    source_name: str | None = None
    assumption_confirmed: bool = False
    observable: str | None = None

    def __post_init__(self) -> None:
        self.time = as_real_float_array(self.time, "time")
        self.correlation = as_real_float_array(self.correlation, "correlation")

    @property
    def input_sha256(self) -> str:
        return compute_input_sha256(
            self.time, self.correlation, self.correlation_kind, self.time_unit
        )


@dataclass
class ValidationReport:
    status: Status
    ok: bool
    issues: tuple[str, ...] = ()
    n_points: int = 0
    dt: float | None = None
    t_max: float | None = None
    c0: float | None = None
    algorithm_version: str = ALGORITHM_VERSION
    input_sha256: str = ""
    synthetic: bool = False


@dataclass
class VolterraSystem:
    """Integrated Volterra discretization: b ~= A K, X = A B (BOOK 5.3-5.4)."""

    time: np.ndarray
    correlation: np.ndarray
    integrated: np.ndarray  # H(t), trapezoid integral of C, H[0] = 0
    convolution: np.ndarray  # A matrix, A[n, j] = dt * w_j * H[n-j] for j < n
    rhs: np.ndarray  # b = 1 - C
    dt: float
    status: Status = Status.READY
    algorithm_version: str = ALGORITHM_VERSION
    input_sha256: str = ""
    synthetic: bool = False


@dataclass
class InversionOptions:
    n_basis: int = DEFAULT_BASIS_COUNT
    n_lambda: int = 31
    lambda_min: float = 1e-10
    lambda_max: float = 1e3
    # BOOK 5.5 freezes GCV-minimum selection over 31 log-spaced lambda
    # candidates; the criterion evaluated on that grid is robust GCV,
    # GCV_alpha = (RSS/N) / (1 - alpha*tr(H)/N)^2 with alpha = 1.4
    # (SPEC 1.1 / ADR-010 ratified; ADR-009 origin, Kim & Gu 2004 /
    # Wood 2006 gamma = 1.4 practice; penalty and grid structure are the
    # BOOK 5.5 originals). The earlier alpha = 1.75 + q = 1.1 variant
    # (ADR-002/005) remains reverted; non-default alpha values are
    # rejected by invert_memory_kernel so the selection detail cannot be
    # re-tuned through the API.
    gcv_alpha: float = 1.4
    # BOOK 5.5 freezes the penalty ||D2 a||. In column-scaled coordinates
    # that is D2 diag(s^(1-q)) a with q = 1. The q = 1.1 variant
    # (ADR-005) was likewise reverted in T013 (ADR-008 adjudication item);
    # non-1 values are rejected by invert_memory_kernel.
    penalty_scale_exponent: float = 1.0
    sensitivity_factor: float = 1.05  # BOOK 5.5 near-optimal neighbourhood


@dataclass
class KernelEstimate:
    time: np.ndarray
    kernel: np.ndarray
    coefficients: np.ndarray
    knots: np.ndarray
    n_basis: int
    lambda_selected: float
    lambda_grid: np.ndarray
    gcv_values: np.ndarray
    condition_number: float
    effective_rank: int
    singular_values: np.ndarray
    residual_norm: float
    residual_rms: float
    sensitivity_diff: float  # max relative kernel diff inside 1.05x GCV neighbourhood
    sensitivity_lambdas: tuple[float, ...] = ()
    # Pointwise min/max of the 1.05x-GCV-neighbourhood kernels (the
    # plotted sensitivity band; additive field, ADR-006 style).
    sensitivity_kernel_low: np.ndarray | None = None
    sensitivity_kernel_high: np.ndarray | None = None
    status: Status = Status.READY
    algorithm_version: str = ALGORITHM_VERSION
    input_sha256: str = ""
    synthetic: bool = False
    solve_seconds: float = 0.0


@dataclass
class DiagnosticsOptions:
    condition_limit: float = 1e8  # BOOK 5.6
    sensitivity_limit: float = 0.10  # BOOK 5.5
    tail_fraction: float = 0.20  # BOOK 5.7 last 20% window
    tail_threshold: float = 0.05  # BOOK 5.7 tail RMS <= 5% of max envelope
    decay_deadline_fraction: float = 0.80  # BOOK 5.7 sustained below by 80% of window
    envelope_window_fraction: float = 0.10  # BOOK 5.7 rolling RMS window
    envelope_min_window: int = 5
    # Sanity bound for the BOOK 5.7 item-5 residual check: residual RMS of
    # the integrated equation, relative to the normalized correlation
    # scale. Clean fits are ~1e-5, 40 dB noise ~1e-2; this only catches
    # gross misfits, it is not a frozen gate threshold.
    residual_rms_limit: float = 0.02


@dataclass
class DecayDecision:
    status: Status
    allowed: bool
    checks: dict[str, bool] = field(default_factory=dict)
    reasons: tuple[str, ...] = ()
    tail_ratio: float | None = None
    decay_time: float | None = None
    tail_slope: float | None = None
    envelope: np.ndarray | None = None
    condition_number: float | None = None
    sensitivity_diff: float | None = None
    # Per-check measured values and the frozen thresholds they were
    # compared against (BOOK 6.4: every gate condition shows PASS/FAIL
    # and its actual number). Keys match ``checks``.
    check_values: dict[str, float | None] = field(default_factory=dict)
    thresholds: dict[str, float] = field(default_factory=dict)
    envelope_window: int | None = None
    max_envelope: float | None = None
    residual_rms: float | None = None
    effective_rank: int | None = None
    algorithm_version: str = ALGORITHM_VERSION
    input_sha256: str = ""
    synthetic: bool = False


@dataclass
class Reconstruction:
    time: np.ndarray
    correlation: np.ndarray
    horizon_factor: float
    status: Status = Status.READY
    dt: float | None = None
    observed_until: float | None = None  # end of observation window
    kernel_support_time: float | None = None  # T_K, gate-confirmed support
    taper_start_time: float | None = None  # smooth truncation start
    end_amplitude: float | None = None  # |C| at the reconstruction end
    kernel_time: np.ndarray | None = None
    kernel_truncated: np.ndarray | None = None  # finite-support kernel used
    algorithm_version: str = ALGORITHM_VERSION
    input_sha256: str = ""
    synthetic: bool = False


@dataclass
class SpectrumOptions:
    window: str | None = None  # None or "hann"
    n_omega: int | None = None


@dataclass
class Spectrum:
    omega: np.ndarray
    spectrum: np.ndarray
    frequency_unit: str
    window: str | None = None
    status: Status = Status.FINITE_HORIZON
    delta_omega: float | None = None
    horizon: float | None = None  # finite integration horizon T
    window_params: dict = field(default_factory=dict)
    time_unit: str = "ps"
    algorithm_version: str = ALGORITHM_VERSION
    input_sha256: str = ""
    synthetic: bool = False


@dataclass
class AnalysisReport:
    status: Status
    input_summary: dict
    kernel: dict | None = None
    decision: dict | None = None
    reconstruction: dict | None = None
    spectrum: dict | None = None
    schema: str = ANALYSIS_SCHEMA
    algorithm_version: str = ALGORITHM_VERSION
    input_sha256: str = ""
    synthetic: bool = False
    exported_files: dict[str, str | None] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "schema": self.schema,
            "status": self.status.value,
            "algorithm_version": self.algorithm_version,
            "input_sha256": self.input_sha256,
            "synthetic": self.synthetic,
            "input": self.input_summary,
            "kernel": self.kernel,
            "decision": self.decision,
            "reconstruction": self.reconstruction,
            "spectrum": self.spectrum,
            "exports": self.exported_files,
        }
