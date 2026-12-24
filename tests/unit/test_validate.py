import numpy as np
import pytest

from kernelscope.core.types import CorrelationInput, Status
from kernelscope.core.validate import validate_correlation


def make(n=401, dt=0.005, **kw):
    t = np.arange(n) * dt
    c = np.exp(-t) * (1.0 + t)  # C(0)=1, C'(0)=0
    kw.setdefault("assumption_confirmed", True)
    return CorrelationInput(time=t, correlation=c, **kw)


def test_valid_input_ready():
    r = validate_correlation(make())
    assert r.status is Status.READY
    assert r.ok
    assert r.n_points == 401
    assert r.dt == pytest.approx(0.005)
    assert r.c0 == pytest.approx(1.0)
    assert len(r.input_sha256) == 64


def test_unconfirmed_assumption_blocked():
    r = validate_correlation(make(assumption_confirmed=False))
    assert r.status is Status.MODEL_ASSUMPTION_UNCONFIRMED
    assert not r.ok


@pytest.mark.parametrize("n", [0, 1, 63, 4097, 5000])
def test_length_bounds(n):
    data = make(n=max(n, 1))
    if n == 0:
        data = CorrelationInput(
            time=np.array([]), correlation=np.array([]), assumption_confirmed=True
        )
    r = validate_correlation(data)
    assert r.status is Status.INPUT_INVALID


@pytest.mark.parametrize("n", [64, 4096])
def test_length_bounds_ok(n):
    assert validate_correlation(make(n=n)).status is Status.READY


def test_nan_and_inf_rejected():
    data = make()
    data.correlation[10] = np.nan
    assert validate_correlation(data).status is Status.INPUT_INVALID
    data = make()
    data.time[10] = np.inf
    assert validate_correlation(data).status is Status.INPUT_INVALID


def test_nonuniform_and_duplicate_time_rejected():
    data = make()
    data.time[100] += 0.001
    assert validate_correlation(data).status is Status.INPUT_INVALID
    data = make()
    data.time[100] = data.time[99]
    assert validate_correlation(data).status is Status.INPUT_INVALID
    data = make()
    data.time = data.time[::-1].copy()
    assert validate_correlation(data).status is Status.INPUT_INVALID


def test_nonzero_start_rejected():
    data = make()
    data.time = data.time + 0.005
    assert validate_correlation(data).status is Status.INPUT_INVALID


def test_c0_tolerance():
    data = make()
    data.correlation = data.correlation * 1.005  # within 1e-2
    assert validate_correlation(data).status is Status.READY
    data = make()
    data.correlation = data.correlation * 1.05
    r = validate_correlation(data)
    assert r.status is Status.INPUT_INVALID
    assert any("C(0)" in s for s in r.issues)


def test_wrong_kind_rejected():
    r = validate_correlation(make(correlation_kind="cross_correlation"))
    assert r.status is Status.INPUT_INVALID


def test_not_normalized_flag_rejected():
    assert validate_correlation(make(normalized=False)).status is Status.INPUT_INVALID


def test_missing_time_unit_rejected():
    assert validate_correlation(make(time_unit="")).status is Status.INPUT_INVALID


def test_length_mismatch_and_2d_rejected():
    data = CorrelationInput(
        time=np.arange(100) * 0.01,
        correlation=np.ones(99),
        assumption_confirmed=True,
    )
    assert validate_correlation(data).status is Status.INPUT_INVALID
    data = CorrelationInput(
        time=np.ones((10, 10)), correlation=np.ones((10, 10)), assumption_confirmed=True
    )
    assert validate_correlation(data).status is Status.INPUT_INVALID


def test_invalid_takes_precedence_over_unconfirmed():
    r = validate_correlation(make(n=10, assumption_confirmed=False))
    assert r.status is Status.INPUT_INVALID


def test_status_enum_complete():
    expected = {
        "READY",
        "INPUT_INVALID",
        "MODEL_ASSUMPTION_UNCONFIRMED",
        "INVERSION_FAILED",
        "REJECT_ILL_CONDITIONED",
        "REJECT_REGULARIZATION_UNSTABLE",
        "REJECT_KERNEL_NOT_DECAYED",
        "EXTRAPOLATION_ALLOWED",
        "RECONSTRUCTION_FAILED",
        "FINITE_HORIZON",
    }
    assert {s.value for s in Status} == expected
