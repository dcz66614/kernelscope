"""T013 independent-review hardening regressions (P2-1..P2-10, P1-2).

Each test reproduces a reviewer probe path and asserts it is now
closed. Gate thresholds and fixture truth are unchanged.
"""

import numpy as np
import pytest

from kernelscope.core.decay import diagnose_kernel
from kernelscope.core.inversion import invert_memory_kernel
from kernelscope.core.types import (
    CorrelationInput,
    DiagnosticsOptions,
    InversionOptions,
    Status,
    ValidationReport,
)
from kernelscope.core.validate import validate_correlation
from kernelscope.core.volterra import build_integrated_volterra_operator
from kernelscope.data.synthetic import get_fixture


def ok_validation() -> ValidationReport:
    return ValidationReport(status=Status.READY, ok=True)


def clean_estimate(fixture_id="KS-A-01"):
    fx = get_fixture(fixture_id)
    system = build_integrated_volterra_operator(fx.time, fx.correlation, synthetic=True)
    return fx, invert_memory_kernel(system)


# P2-1: complex input must be rejected, not silently truncated.
def test_complex_correlation_rejected():
    fx = get_fixture("KS-A-01")
    complex_c = fx.correlation + 0.5j * np.sin(fx.time)
    with pytest.raises(ValueError, match="real"):
        CorrelationInput(time=fx.time, correlation=complex_c, assumption_confirmed=True)
    with pytest.raises(ValueError, match="real"):
        build_integrated_volterra_operator(fx.time, complex_c)


# P2-2: NaN input yields INVERSION_FAILED, not LinAlgError.
def test_nan_inversion_returns_failed_status():
    fx = get_fixture("KS-A-01")
    correlation = fx.correlation.copy()
    correlation[10] = np.nan
    system = build_integrated_volterra_operator(fx.time, correlation, synthetic=True)
    estimate = invert_memory_kernel(system)
    assert estimate.status is Status.INVERSION_FAILED
    decision = diagnose_kernel(estimate, validation=ok_validation())
    assert decision.status is Status.INVERSION_FAILED
    assert not decision.allowed


def test_inf_inversion_returns_failed_status():
    fx = get_fixture("KS-A-01")
    correlation = fx.correlation.copy()
    correlation[10] = np.inf
    system = build_integrated_volterra_operator(fx.time, correlation, synthetic=True)
    assert invert_memory_kernel(system).status is Status.INVERSION_FAILED


# P2-3: options cannot relax frozen thresholds / grid.
@pytest.mark.parametrize(
    "options",
    [
        DiagnosticsOptions(condition_limit=1e12),
        DiagnosticsOptions(sensitivity_limit=0.5),
        DiagnosticsOptions(tail_threshold=0.5),
        DiagnosticsOptions(decay_deadline_fraction=0.99),
        DiagnosticsOptions(tail_fraction=0.05),
        DiagnosticsOptions(envelope_window_fraction=0.5),
        DiagnosticsOptions(residual_rms_limit=1.0),
    ],
)
def test_diagnostics_options_cannot_relax_frozen_thresholds(options):
    _, estimate = clean_estimate()
    with pytest.raises(ValueError, match="frozen"):
        diagnose_kernel(estimate, options, validation=ok_validation())


def test_relaxed_options_cannot_allow_constant_kernel():
    """Reviewer probe: fully relaxed options allowed KS-D; now refused."""
    _, estimate = clean_estimate("KS-D-01")
    relaxed = DiagnosticsOptions(
        condition_limit=1e12,
        sensitivity_limit=10.0,
        tail_threshold=10.0,
        decay_deadline_fraction=1.0,
        residual_rms_limit=10.0,
    )
    with pytest.raises(ValueError):
        diagnose_kernel(estimate, relaxed, validation=ok_validation())
    decision = diagnose_kernel(estimate, validation=ok_validation())
    assert not decision.allowed


@pytest.mark.parametrize("n_lambda", [0, 5, 30, 32, 61])
def test_n_lambda_must_be_frozen_31(n_lambda):
    fx = get_fixture("KS-A-01")
    system = build_integrated_volterra_operator(fx.time, fx.correlation, synthetic=True)
    with pytest.raises(ValueError, match="31"):
        invert_memory_kernel(system, InversionOptions(n_lambda=n_lambda))


def test_sensitivity_factor_must_be_frozen():
    fx = get_fixture("KS-A-01")
    system = build_integrated_volterra_operator(fx.time, fx.correlation, synthetic=True)
    with pytest.raises(ValueError, match="1.05"):
        invert_memory_kernel(system, InversionOptions(sensitivity_factor=1.01))


def test_validate_still_ready_for_real_input():
    fx = get_fixture("KS-A-01")
    data = CorrelationInput(
        time=fx.time, correlation=fx.correlation, assumption_confirmed=True
    )
    assert validate_correlation(data).status is Status.READY


# P2-4: unconfirmed renormalization must not report ALLOWED.
def test_renormalization_pending_status_not_allowed():
    from kernelscope.ui.layout import run_pipeline

    fx = get_fixture("KS-A-01")
    data = fx.as_input(assumption_confirmed=True)
    data.correlation = data.correlation * (1.0 - 1e-9)
    state = run_pipeline(data, source_label="LOCAL_IMPORT")
    assert state.blocked_reason is not None
    assert state.reconstruction is None
    assert state.decision.status is Status.MODEL_ASSUMPTION_UNCONFIRMED
    assert not state.decision.allowed
    assert state.report.status is Status.MODEL_ASSUMPTION_UNCONFIRMED
    assert state.report.to_dict()["status"] != "EXTRAPOLATION_ALLOWED"


# P2-6: JSON metadata strictness.
def _json_obj():
    from kernelscope.io.json_io import correlation_to_dict

    fx = get_fixture("KS-A-01")
    return correlation_to_dict(fx.as_input(assumption_confirmed=True))


@pytest.mark.parametrize("bad", [[1, 2], "text", 42, None])
def test_json_non_dict_payload_rejected(bad):
    from kernelscope.io.json_io import correlation_from_dict

    with pytest.raises(ValueError, match="JSON object"):
        correlation_from_dict(bad)


def test_json_metadata_strict_types():
    from kernelscope.io.json_io import correlation_from_dict

    obj = _json_obj()
    obj["metadata"] = "not-a-dict"
    with pytest.raises(ValueError, match="metadata"):
        correlation_from_dict(obj)

    obj = _json_obj()
    obj["metadata"]["synthetic"] = "false"  # bool("false") is True: must not coerce
    with pytest.raises(ValueError, match="synthetic"):
        correlation_from_dict(obj)

    obj = _json_obj()
    obj["metadata"]["seed"] = "abc"
    with pytest.raises(ValueError, match="seed"):
        correlation_from_dict(obj)

    obj = _json_obj()
    del obj["metadata"]["correlation_kind"]
    with pytest.raises(ValueError, match="correlation_kind"):
        correlation_from_dict(obj)

    obj = _json_obj()
    del obj["metadata"]
    with pytest.raises(ValueError, match="metadata"):
        correlation_from_dict(obj)


# P2-9: rejected decision + failed reconstruction keeps rejection status.
def test_build_report_rejection_not_masked_by_failed_reconstruction():
    from kernelscope.core.types import Reconstruction
    from kernelscope.report.build_report import build_analysis_report

    fx, estimate = clean_estimate("KS-D-01")
    data = fx.as_input(assumption_confirmed=True)
    validation = validate_correlation(data)
    decision = diagnose_kernel(estimate, validation=validation)
    assert decision.status is Status.REJECT_KERNEL_NOT_DECAYED
    failed = Reconstruction(
        time=np.array([0.0, 0.005]),
        correlation=np.array([1.0, 0.99]),
        horizon_factor=3,
        status=Status.RECONSTRUCTION_FAILED,
    )
    report = build_analysis_report(data, validation, estimate, decision, failed, None)
    assert report.status is Status.REJECT_KERNEL_NOT_DECAYED
    assert report.reconstruction is None


# P2-10: sensitivity band is the neighbourhood kernel envelope.
def test_sensitivity_envelope_brackets_estimate():
    _, estimate = clean_estimate("KS-B-02-n60")
    low, high = estimate.sensitivity_kernel_low, estimate.sensitivity_kernel_high
    assert low is not None and high is not None
    assert np.all(low <= estimate.kernel + 1e-12)
    assert np.all(high >= estimate.kernel - 1e-12)
    # Robust-GCV (alpha=1.4, ADR-009) neighbourhood is wide on noisy
    # data: envelope is not a
    # constant-width band.
    widths = high - low
    assert widths.max() > 10 * max(widths.min(), 1e-12)
    from kernelscope.ui.plots import kernel_figure

    names = [trace.name for trace in kernel_figure(estimate).data]
    assert any("envelope (min/max" in (name or "") for name in names)


# P2-5: default omega grid is dense enough for the G-K5 mask.
def test_default_omega_grid_dense():
    from kernelscope.core.spectrum import compute_correlation_spectrum

    t = np.linspace(0.0, 2.0, 401)
    spectrum = compute_correlation_spectrum(t, np.exp(-t))
    assert spectrum.omega.size >= 3208
    mask = spectrum.spectrum > 0.05 * np.max(spectrum.spectrum)
    assert mask.sum() >= 20  # was ~3 on the old <=1024-point grid


# P1-2: genuine ill-conditioned / unstable rejection paths are reachable.
# (KS-F clean fixtures are rejected by the decay checks, not by
# condition/sensitivity -- see ADR-007/008; these constructions prove
# the cond and sensitivity rejection paths themselves fire.)
def test_ill_conditioned_synthetic_input_rejected_by_condition():
    """64-point window with 48 basis functions: design is near-singular.

    Column-normalized cond ~4e16 >> 1e8 frozen limit, while every other
    gate check passes, so REJECT_ILL_CONDITIONED is the sole reason.
    """
    t = np.linspace(0.0, 0.1, 64)
    correlation = np.exp(-t / 0.03)
    correlation[0] = 1.0
    data = CorrelationInput(time=t, correlation=correlation, assumption_confirmed=True)
    validation = validate_correlation(data)
    assert validation.ok
    system = build_integrated_volterra_operator(t, correlation)
    estimate = invert_memory_kernel(system, InversionOptions(n_basis=48))
    assert estimate.condition_number > 1e8
    decision = diagnose_kernel(estimate, validation=validation)
    assert decision.status is Status.REJECT_ILL_CONDITIONED
    assert not decision.allowed
    assert not decision.checks["condition"]
    assert decision.checks["sensitivity"]
    assert decision.checks["tail_rms"]


def test_sensitivity_rejection_reachable_on_noisy_input():
    """60 dB robust-GCV (alpha=1.4) neighbourhood sensitivity >> 10% rejects."""
    fx, estimate = clean_estimate("KS-B-02-n60")
    assert estimate.sensitivity_diff > 0.10
    data = fx.as_input(assumption_confirmed=True)
    decision = diagnose_kernel(estimate, validation=validate_correlation(data))
    assert decision.status is Status.REJECT_REGULARIZATION_UNSTABLE
    assert not decision.checks["sensitivity"]
    from kernelscope.core.reconstruct import reconstruct_correlation

    with pytest.raises(ValueError, match="refused"):
        reconstruct_correlation(estimate, decision, 3)
