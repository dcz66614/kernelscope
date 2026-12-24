"""Decay gate decisions on synthetic fixtures (T007, BOOK 5.5-5.7, G-K6).

Frozen thresholds are applied as written. Fixture parameters were
calibrated in wave 3 (ADR-007; BOOK 11 freezes parameter families, not
values) after the pre-calibration table produced two expectation
mismatches, retained in reports/archive_pre_calibration/:

* KS-C clean was 0/10 allowed (gamma * t_max = 1.5-4.0, true tail
  envelope up to 27% of max). Calibrated gamma * t_max in [5.1, 5.5]
  gives true tail ~1% and decay start ~0.56-0.65 of the window.
* KS-F clean was 10/10 allowed despite expected_gate="reject" (fast
  near-cancellation kernels genuinely decayed in-window, sensitivity
  ~0). Calibrated timescales are comparable to the window
  (tau1 / t_max >= 1.1 for cancelling pairs), so the net kernel has
  not decayed and the frozen decay checks reject. Clean
  condition/sensitivity cannot be made to fire for this family
  (ADR-007 probes); with 60/40 dB noise sensitivity does fire.

Rejection set with zero false allows: every KS-D/E/F fixture, clean
and noise variants = 54 fixtures (>= 20, G-K6).
Qualified clean KS-A/B/C allow rate: 30/30.
60 dB KS-A/B/C allow rate: 0/12 under the spec-faithful BOOK 5.5
configuration (robust GCV alpha=1.4, ADR-009; q=1 penalty restored
in T013/ADR-008): the
1.05x GCV neighbourhood reaches near-zero lambda, so sensitivity
exceeds 10% on every 60 dB fixture and the gate rejects all of them,
including the over-gate ones. Full table:
reports/T007_decay_gate.json (scripts/repro_p064.py --decay-gate).
"""

import numpy as np
import pytest

from kernelscope.core.decay import CHECK_KEYS, diagnose_kernel
from kernelscope.core.diagnostics import (
    column_normalized_condition,
    envelope_window,
    rolling_rms_envelope,
)
from kernelscope.core.types import (
    DiagnosticsOptions,
    KernelEstimate,
    Status,
    ValidationReport,
)
from kernelscope.data.synthetic import list_fixture_specs
from tests.numerical.gate_fixtures import kernel_error, rejection_noise_specs, run_gate

SPECS = list_fixture_specs()


def ids(predicate):
    return [s.fixture_id for s in SPECS if predicate(s)]


CLEAN_AB = ids(lambda s: s.family in ("KS-A", "KS-B") and s.noise_snr_db is None)
CLEAN_C = ids(lambda s: s.family == "KS-C" and s.noise_snr_db is None)
CLEAN_DE = ids(lambda s: s.family in ("KS-D", "KS-E") and s.noise_snr_db is None)
CLEAN_F = ids(lambda s: s.family == "KS-F" and s.noise_snr_db is None)
NOISE_ABC_60 = ids(lambda s: s.noise_snr_db == 60.0)
NOISE_ABC_40 = ids(lambda s: s.noise_snr_db == 40.0)
REJECTION_NOISE = [s.fixture_id for s in rejection_noise_specs()]


# --- envelope / diagnostics units -------------------------------------------


def test_envelope_window_is_10_percent_at_least_5():
    options = DiagnosticsOptions()
    assert envelope_window(401, options) == 40
    assert envelope_window(512, options) == 51
    assert envelope_window(30, options) == 5


def test_envelope_of_constant_kernel_is_constant():
    envelope = rolling_rms_envelope(np.full(401, 0.7), 40)
    assert np.allclose(envelope, 0.7)


def test_envelope_ignores_zero_crossings():
    t = np.linspace(0.0, 4.0, 401)
    kernel = np.cos(20.0 * t)  # undamped oscillation, zero crossings galore
    envelope = rolling_rms_envelope(kernel, 40)
    assert np.min(envelope) > 0.5  # RMS envelope stays ~1/sqrt(2), no fake decay


def test_column_normalized_condition():
    cond, singular, rank = column_normalized_condition(np.diag([1.0, 1e-9]))
    # Column normalization makes both columns unit norm: cond == 1.
    assert cond == pytest.approx(1.0)
    assert singular.size == 2
    assert rank == 2
    cond, _, rank = column_normalized_condition(np.ones((4, 2)))
    assert cond > 1e15  # numerically singular
    assert rank == 1


# --- fixture gate outcomes ---------------------------------------------------


@pytest.mark.parametrize("fixture_id", CLEAN_AB)
def test_clean_ab_allowed(fixture_id):
    _, _, decision = run_gate(fixture_id)
    assert decision.allowed, decision.reasons
    assert decision.status is Status.EXTRAPOLATION_ALLOWED
    assert all(decision.checks.values())


@pytest.mark.parametrize("fixture_id", CLEAN_C)
def test_clean_c_allowed_after_calibration(fixture_id):
    fx, _, decision = run_gate(fixture_id)
    assert decision.allowed, decision.reasons
    assert decision.status is Status.EXTRAPOLATION_ALLOWED
    assert all(decision.checks.values())
    # Calibrated envelope margins (ADR-007): tail well under the frozen
    # 5% limit, decay start well before the 80% deadline.
    assert decision.tail_ratio <= 0.025
    assert decision.decay_time <= 0.70 * fx.spec.t_max


@pytest.mark.parametrize("fixture_id", CLEAN_DE)
def test_clean_de_rejected(fixture_id):
    _, _, decision = run_gate(fixture_id)
    assert not decision.allowed
    assert decision.status is Status.REJECT_KERNEL_NOT_DECAYED
    assert decision.tail_ratio > 0.5


@pytest.mark.parametrize("fixture_id", REJECTION_NOISE)
def test_rejection_noise_variants_rejected(fixture_id):
    _, _, decision = run_gate(fixture_id)
    assert not decision.allowed, f"{fixture_id} falsely allowed: {decision.reasons}"


def test_rejection_set_zero_false_allows():
    # Clean KS-D/E/F (30) + D/E/F noise variants (24) = 54 >= 20 (G-K6).
    rejection_set = CLEAN_DE + CLEAN_F + REJECTION_NOISE
    assert len(rejection_set) >= 20
    false_allows = [fid for fid in rejection_set if run_gate(fid)[2].allowed]
    assert false_allows == []


@pytest.mark.parametrize("fixture_id", CLEAN_F)
def test_clean_f_rejected_by_decay_checks(fixture_id):
    """KS-F clean is rejected by the frozen decay checks (ADR-007).

    The estimate itself is accurate and sensitivity/condition pass;
    the net near-cancellation kernel simply has not decayed to the 5%
    envelope inside the window, so extrapolation is refused.
    """
    _, estimate, decision = run_gate(fixture_id)
    assert not decision.allowed
    assert decision.status is Status.REJECT_KERNEL_NOT_DECAYED
    assert kernel_error(fixture_id) <= 0.05
    assert decision.checks["sensitivity"]
    assert decision.checks["condition"]
    assert not decision.checks["tail_rms"]
    assert not decision.checks["decay_deadline"]
    assert decision.tail_ratio > 0.05


def test_60db_allow_set_is_sensitivity_limited():
    # Robust GCV alpha=1.4 (ADR-009): sensitivity > 10% on all 12,
    # so none is extrapolated -- including the G-K2 over-gate fixtures.
    allowed = {fid for fid in NOISE_ABC_60 if run_gate(fid)[2].allowed}
    assert allowed == set()
    for fid in ("KS-A-02-n60", "KS-B-02-n60", "KS-C-01-n60", "KS-C-03-n60"):
        _, _, decision = run_gate(fid)
        assert decision.status is Status.REJECT_REGULARIZATION_UNSTABLE


def test_40db_allow_set():
    # Robust GCV alpha=1.4 (ADR-009): all 40 dB fixtures are
    # sensitivity-rejected, satisfying G-K3 by rejection.
    allowed = {fid for fid in NOISE_ABC_40 if run_gate(fid)[2].allowed}
    assert allowed == set()


def test_decision_reports_every_check_with_values():
    _, _, decision = run_gate("KS-D-01")
    assert tuple(decision.checks) == CHECK_KEYS
    assert set(decision.check_values) == set(CHECK_KEYS)
    assert set(decision.thresholds) == set(CHECK_KEYS)
    assert len(decision.reasons) >= len(CHECK_KEYS)
    assert decision.envelope is not None and decision.envelope.size == 401
    assert decision.envelope_window == 40


# --- fabricated-estimate status precedence -----------------------------------


def fabricated_estimate(**overrides) -> KernelEstimate:
    t = np.linspace(0.0, 2.0, 401)
    fields = dict(
        time=t,
        kernel=np.exp(-t / 0.2),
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
    fields.update(overrides)
    return KernelEstimate(**fields)


def ok_validation() -> ValidationReport:
    return ValidationReport(status=Status.READY, ok=True)


def test_fabricated_decayed_kernel_allowed():
    decision = diagnose_kernel(fabricated_estimate(), validation=ok_validation())
    assert decision.allowed, decision.reasons


def test_missing_validation_defaults_to_rejection():
    """P1-3 regression: diagnose_kernel(estimate) must not allow.

    Reviewer bypass path: KS-A-01 with assumption_confirmed=False
    validates as MODEL_ASSUMPTION_UNCONFIRMED, but omitting validation
    previously returned EXTRAPOLATION_ALLOWED and reconstruction ran.
    """
    from kernelscope.core.inversion import invert_memory_kernel
    from kernelscope.core.reconstruct import reconstruct_correlation
    from kernelscope.core.validate import validate_correlation
    from kernelscope.core.volterra import build_integrated_volterra_operator
    from kernelscope.data.synthetic import get_fixture

    fx = get_fixture("KS-A-01")
    data = fx.as_input(assumption_confirmed=False)
    validation = validate_correlation(data)
    assert validation.status is Status.MODEL_ASSUMPTION_UNCONFIRMED
    system = build_integrated_volterra_operator(
        fx.time, fx.correlation, input_sha256=data.input_sha256, synthetic=True
    )
    estimate = invert_memory_kernel(system)
    decision = diagnose_kernel(estimate)  # validation omitted: the bypass
    assert decision.status is Status.MODEL_ASSUMPTION_UNCONFIRMED
    assert not decision.allowed
    assert not decision.checks["input_residual"]
    with pytest.raises((ValueError, RuntimeError)):
        reconstruct_correlation(estimate, decision, 3)


def test_ill_conditioned_status():
    decision = diagnose_kernel(
        fabricated_estimate(condition_number=1e9), validation=ok_validation()
    )
    assert decision.status is Status.REJECT_ILL_CONDITIONED
    assert not decision.checks["condition"]


def test_regularization_unstable_status():
    decision = diagnose_kernel(
        fabricated_estimate(sensitivity_diff=0.5), validation=ok_validation()
    )
    assert decision.status is Status.REJECT_REGULARIZATION_UNSTABLE
    assert not decision.checks["sensitivity"]


def test_nonfinite_kernel_is_inversion_failed():
    kernel = np.exp(-np.linspace(0.0, 2.0, 401) / 0.2)
    kernel[10] = np.nan
    decision = diagnose_kernel(fabricated_estimate(kernel=kernel), validation=ok_validation())
    assert decision.status is Status.INVERSION_FAILED
    assert not decision.allowed


def test_zero_kernel_rejected():
    decision = diagnose_kernel(
        fabricated_estimate(kernel=np.zeros(401)), validation=ok_validation()
    )
    assert not decision.allowed


def test_unconfirmed_assumption_blocks_gate():
    validation = ValidationReport(
        status=Status.MODEL_ASSUMPTION_UNCONFIRMED, ok=False, issues=("not confirmed",)
    )
    decision = diagnose_kernel(fabricated_estimate(), validation=validation)
    assert decision.status is Status.MODEL_ASSUMPTION_UNCONFIRMED
    assert not decision.allowed
    assert not decision.checks["input_residual"]
