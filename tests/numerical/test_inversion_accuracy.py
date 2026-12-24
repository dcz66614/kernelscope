"""Kernel inversion accuracy vs synthetic truth (BOOK 12, FR05/FR06).

Clean KS-A/B/C gate: relative L2 kernel error <= 5% (G-K1) -- asserted here.
Noisy fixtures: the 60 dB <= 5% release gate (G-K2) is NOT met on every
fixture with white per-point noise under the spec-faithful BOOK 5.5
configuration (robust GCV alpha=1.4 per ADR-009, ||D2 a|| penalty
q=1 restored in T013/ADR-008); scripts/gate_probe.py reports the exact
per-fixture numbers. These tests assert regression bounds and the protective
property that large-error noisy estimates carry >10% GCV-neighbourhood
sensitivity, i.e. the decay gate (T007) will reject rather than extrapolate.
"""

import numpy as np
import pytest

from kernelscope.core.inversion import invert_memory_kernel, relative_kernel_error
from kernelscope.core.types import InversionOptions, Status
from kernelscope.core.volterra import build_integrated_volterra_operator
from kernelscope.data.synthetic import generate_fixture, get_fixture, list_fixture_specs


def invert_fixture(fixture_id, options=None):
    fx = get_fixture(fixture_id)
    system = build_integrated_volterra_operator(
        fx.time, fx.correlation, input_sha256=fx.as_input().input_sha256, synthetic=True
    )
    return fx, invert_memory_kernel(system, options)


CLEAN_ABC = [
    s.fixture_id
    for s in list_fixture_specs()
    if s.family in ("KS-A", "KS-B", "KS-C") and s.noise_snr_db is None
]


@pytest.mark.parametrize("fixture_id", CLEAN_ABC)
def test_clean_kernel_error_within_gate(fixture_id):
    fx, est = invert_fixture(fixture_id)
    assert est.status is Status.READY
    assert est.condition_number <= 1e8
    err = relative_kernel_error(est.kernel, fx.kernel_true)
    assert err <= 0.05, f"{fixture_id}: relative L2 error {err:.4%}"


def test_gcv_grid_and_diagnostics():
    _, est = invert_fixture("KS-A-01")
    assert est.lambda_grid.size == 31
    assert np.all(np.diff(np.log10(est.lambda_grid)) > 0)
    assert est.lambda_selected in est.lambda_grid
    assert np.all(np.isfinite(est.gcv_values))
    assert est.effective_rank == est.n_basis
    assert est.singular_values.size == est.n_basis
    assert est.residual_rms < 1e-6
    assert np.isfinite(est.sensitivity_diff)


@pytest.mark.parametrize("n_basis", [12, 24, 32, 48])
def test_basis_count_options(n_basis):
    fx, est = invert_fixture("KS-B-01", InversionOptions(n_basis=n_basis))
    assert est.coefficients.size == n_basis
    assert relative_kernel_error(est.kernel, fx.kernel_true) <= 0.05


def test_invalid_basis_count_rejected():
    fx = get_fixture("KS-A-01")
    system = build_integrated_volterra_operator(fx.time, fx.correlation)
    with pytest.raises(ValueError):
        invert_memory_kernel(system, InversionOptions(n_basis=16))


def test_reproducible():
    _, est1 = invert_fixture("KS-C-01-n60")
    _, est2 = invert_fixture("KS-C-01-n60")
    assert np.max(np.abs(est1.kernel - est2.kernel)) <= 1e-10
    assert est1.lambda_selected == est2.lambda_selected


NOISY = [s for s in list_fixture_specs() if s.noise_snr_db is not None]


@pytest.mark.parametrize("spec", NOISY, ids=[s.fixture_id for s in NOISY])
def test_noisy_estimates_are_bounded_or_flagged_unstable(spec):
    fx = generate_fixture(spec)
    system = build_integrated_volterra_operator(fx.time, fx.correlation, synthetic=True)
    est = invert_memory_kernel(system)
    err = relative_kernel_error(est.kernel, fx.kernel_true)
    assert np.isfinite(err)
    if spec.noise_snr_db == 60.0:
        # Regression bound (observed max ~6.3% ADR-009); gate is 5%.
        assert err <= 0.10, f"{spec.fixture_id}: {err:.2%}"
    else:
        # BOOK 12: 40 dB error <= 10% OR the estimate must be rejected.
        # Sensitivity > 10% is the rejection trigger available at this stage.
        assert err <= 0.10 or est.sensitivity_diff > 0.10, (
            f"{spec.fixture_id}: err {err:.2%} with sensitivity "
            f"{est.sensitivity_diff:.2%} would be falsely allowed"
        )


def test_adr009_defaults_and_deviation_rejected():
    """ADR-009 defaults: robust GCV alpha=1.4, BOOK 5.5 ||D2 a|| penalty (q=1).

    The penalty form is the BOOK 5.5 original and non-spec penalty
    parameters stay rejected; alpha is a frozen GCV-selection detail,
    so any other alpha (including plain GCV alpha=1) is also rejected
    rather than silently selectable.
    """
    options = InversionOptions()
    assert options.gcv_alpha == 1.4
    assert options.penalty_scale_exponent == 1.0
    fx = get_fixture("KS-B-02-n60")
    system = build_integrated_volterra_operator(fx.time, fx.correlation, synthetic=True)
    est = invert_memory_kernel(system)
    # ADR-009 measured error on this fixture: 6.23% (still over the 5%
    # G-K2 gate; sensitivity-rejected, see ADR-009 three-set table).
    assert relative_kernel_error(est.kernel, fx.kernel_true) == pytest.approx(0.0623, abs=2e-3)
    assert est.sensitivity_diff > 0.10
    with pytest.raises(ValueError):
        invert_memory_kernel(system, InversionOptions(gcv_alpha=1.0))
    with pytest.raises(ValueError):
        invert_memory_kernel(system, InversionOptions(gcv_alpha=1.75))
    with pytest.raises(ValueError):
        invert_memory_kernel(system, InversionOptions(penalty_scale_exponent=1.1))
    # T014 re-review P3-1: lambda grid range is frozen 1e-10..1e3;
    # narrowing (or widening) it via options is rejected.
    assert options.lambda_min == 1e-10 and options.lambda_max == 1e3
    with pytest.raises(ValueError, match="lambda grid range"):
        invert_memory_kernel(
            system, InversionOptions(lambda_min=1e-3, lambda_max=1e-2)
        )
    with pytest.raises(ValueError, match="lambda grid range"):
        invert_memory_kernel(system, InversionOptions(lambda_max=1e4))
