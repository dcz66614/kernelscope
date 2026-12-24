"""Independent Oracle vs synthetic truth (T006, PLAN 7.3).

The Oracle (tests/numerical/oracle_forward.py) must not import production
inversion/Volterra/reconstruction code; agreement with the DOP853 truth
generator is then a genuine cross-check. Full 84-fixture evidence:
scripts/repro_p064.py --oracle-only -> reports/T006_oracle.json.
"""

import pathlib

import numpy as np
import pytest

from kernelscope.data.synthetic import get_fixture
from tests.numerical.oracle_forward import (
    analytic_correlation,
    explicit_integrated_residual,
    oracle_correlation,
    oracle_kernel,
    oracle_spectrum,
)

# One representative per family: 3 decaying (A/B/C) + 3 rejection (D/E/F).
REPRESENTATIVES = ["KS-A-01", "KS-B-02", "KS-C-03", "KS-D-04", "KS-E-01", "KS-F-01"]


def test_oracle_imports_no_production_code():
    source = pathlib.Path(__file__).with_name("oracle_forward.py").read_text()
    for forbidden in (
        "kernelscope.core.inversion",
        "kernelscope.core.volterra",
        "kernelscope.core.reconstruct",
        "from kernelscope",
        "import kernelscope",
    ):
        assert forbidden not in source


@pytest.mark.parametrize("fixture_id", REPRESENTATIVES)
def test_oracle_matches_synthetic_truth(fixture_id):
    fx = get_fixture(fixture_id)
    c_oracle = oracle_correlation(fx.spec.family, fx.spec.params, fx.time)
    k_oracle = oracle_kernel(fx.spec.family, fx.spec.params, fx.time)
    assert np.max(np.abs(c_oracle - fx.correlation_true)) <= 1e-9
    assert np.max(np.abs(k_oracle - fx.kernel_true)) <= 1e-12


@pytest.mark.parametrize("fixture_id", ["KS-A-02", "KS-D-03", "KS-E-02"])
def test_analytic_correlation_matches_rk4(fixture_id):
    fx = get_fixture(fixture_id)
    c_analytic = analytic_correlation(fx.spec.family, fx.spec.params, fx.time)
    assert c_analytic is not None
    assert np.max(np.abs(c_analytic - fx.correlation_true)) <= 1e-9


def test_analytic_unavailable_for_bcf():
    t = np.linspace(0.0, 1.0, 11)
    assert analytic_correlation("KS-B", (1.0, 0.1, 0.5, 0.6), t) is None
    assert analytic_correlation("KS-C", (1.5, 1.6, 6.0), t) is None
    assert analytic_correlation("KS-F", (2.0, 2.4, -1.9, 2.52), t) is None


@pytest.mark.parametrize("fixture_id", REPRESENTATIVES)
def test_integrated_equation_residual_is_trapezoid_sized(fixture_id):
    fx = get_fixture(fixture_id)
    residual = explicit_integrated_residual(fx.time, fx.correlation_true, fx.kernel_true)
    # Exact truth on the grid leaves only the O(dt^2) trapezoid error.
    assert residual <= 5e-4


def test_oracle_extends_beyond_observation_window():
    fx = get_fixture("KS-A-01")
    t_long = np.linspace(0.0, 5.0 * fx.spec.t_max, 5 * (fx.time.size - 1) + 1)
    c_long = oracle_correlation(fx.spec.family, fx.spec.params, t_long)
    assert c_long[0] == 1.0
    assert np.all(np.isfinite(c_long))
    # Overlap region agrees with the fixture truth.
    assert np.max(np.abs(c_long[: fx.time.size] - fx.correlation_true)) <= 1e-9


def test_oracle_spectrum_of_constant_kernel():
    # KS-D: C(t) = cos(sqrt(A0) t); S(0) = 2 * sin(sqrt(A0) T) / sqrt(A0).
    a0, horizon = 0.25, 3.0
    t = np.linspace(0.0, horizon, 3001)
    c = analytic_correlation("KS-D", (a0,), t)
    s0 = oracle_spectrum(t, c, np.array([0.0]))[0]
    expected = 2.0 * np.sin(np.sqrt(a0) * horizon) / np.sqrt(a0)
    assert abs(s0 - expected) <= 1e-6
