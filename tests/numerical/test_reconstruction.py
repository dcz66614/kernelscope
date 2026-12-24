"""Long-time reconstruction vs independent Oracle truth (T008, G-K4).

Gate-passing fixtures (34: clean KS-A/B/C, 3x 60 dB, 1x 40 dB; ADR-007)
are reconstructed at 2x/3x/5x and compared with Oracle C(t) extended
beyond the observation window. Measured maxima: extrapolation-region
RMSE 0.62%, full-grid RMSE 0.55% (gate: 5%). Per-fixture table:
reports/T008_reconstruction.json.
"""

import numpy as np
import pytest

from kernelscope.core.reconstruct import reconstruct_correlation, truncate_kernel
from kernelscope.core.types import DecayDecision, KernelEstimate, Status
from tests.numerical.gate_fixtures import all_gate_specs, oracle_truth_5x, run_gate

ALLOWED = [s.fixture_id for s in all_gate_specs() if run_gate(s.fixture_id)[2].allowed]
REJECTED = ["KS-F-01", "KS-D-01", "KS-E-01", "KS-B-02-n60", "KS-F-01-n60"]


def rmse(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.sqrt(np.mean((a - b) ** 2)))


@pytest.mark.parametrize("fixture_id", ALLOWED)
@pytest.mark.parametrize("factor", [2, 3, 5])
def test_reconstruction_rmse_within_gate(fixture_id, factor):
    fx, estimate, decision = run_gate(fixture_id)
    rec = reconstruct_correlation(estimate, decision, factor)
    assert rec.status is Status.EXTRAPOLATION_ALLOWED
    assert rec.time[-1] == pytest.approx(factor * fx.spec.t_max)
    assert rec.correlation[0] == 1.0
    _, truth5 = oracle_truth_5x(fixture_id)
    truth = truth5[: rec.time.size]
    assert rmse(rec.correlation, truth) <= 0.05
    extrapolation = rec.time > fx.spec.t_max
    assert rmse(rec.correlation[extrapolation], truth[extrapolation]) <= 0.05


@pytest.mark.parametrize("fixture_id", REJECTED)
def test_rejected_status_cannot_reconstruct(fixture_id):
    _, estimate, decision = run_gate(fixture_id)
    assert not decision.allowed
    with pytest.raises(ValueError, match="reconstruction refused"):
        reconstruct_correlation(estimate, decision, 3)


@pytest.mark.parametrize("factor", [1, 2.5, 4, 6, 10])
def test_horizon_factor_restricted_to_2_3_5(factor):
    _, estimate, decision = run_gate("KS-A-01")
    with pytest.raises(ValueError, match="horizon_factor"):
        reconstruct_correlation(estimate, decision, factor)


def test_truncation_is_smooth_and_finite_support():
    _, estimate, decision = run_gate("KS-B-01")
    rec = reconstruct_correlation(estimate, decision, 3)
    assert rec.kernel_support_time == pytest.approx(estimate.time[-1])
    assert rec.taper_start_time == pytest.approx(0.9 * estimate.time[-1])
    assert rec.kernel_truncated[-1] == 0.0
    before = estimate.time <= rec.taper_start_time
    assert np.allclose(rec.kernel_truncated[before], estimate.kernel[before])
    assert rec.observed_until == pytest.approx(estimate.time[-1])
    assert rec.end_amplitude == pytest.approx(abs(rec.correlation[-1]))


def test_truncate_kernel_unit():
    t = np.linspace(0.0, 2.0, 401)
    truncated, taper_start, support = truncate_kernel(t, np.ones_like(t))
    assert support == 2.0
    assert taper_start == pytest.approx(1.8)
    assert truncated[-1] == 0.0
    assert np.all(truncated[t <= taper_start] == 1.0)
    assert np.all(np.diff(truncated[t > taper_start]) <= 0)


def fabricated(kernel: np.ndarray) -> tuple[KernelEstimate, DecayDecision]:
    t = np.linspace(0.0, 2.0, 401)
    estimate = KernelEstimate(
        time=t,
        kernel=kernel,
        coefficients=np.zeros(24),
        knots=np.linspace(0.0, 2.0, 28),
        n_basis=24,
        lambda_selected=1e-3,
        lambda_grid=np.logspace(-10, 3, 31),
        gcv_values=np.ones(31),
        condition_number=1e5,
        effective_rank=24,
        singular_values=np.ones(24),
        residual_norm=1e-8,
        residual_rms=1e-9,
        sensitivity_diff=0.01,
    )
    decision = DecayDecision(status=Status.EXTRAPOLATION_ALLOWED, allowed=True)
    return estimate, decision


def test_divergence_returns_reconstruction_failed():
    # Strongly negative kernel: C grows exponentially and must be caught.
    t = np.linspace(0.0, 2.0, 401)
    estimate, decision = fabricated(-30.0 * np.exp(-t / 0.5))
    rec = reconstruct_correlation(estimate, decision, 5)
    assert rec.status is Status.RECONSTRUCTION_FAILED
    assert np.all(np.isfinite(rec.correlation))
    assert rec.time.size < 5 * 400 + 1  # truncated before the bad point


def test_nonfinite_kernel_refused():
    kernel = np.exp(-np.linspace(0.0, 2.0, 401) / 0.2)
    kernel[5] = np.inf
    estimate, decision = fabricated(kernel)
    with pytest.raises(ValueError, match="finite"):
        reconstruct_correlation(estimate, decision, 3)
