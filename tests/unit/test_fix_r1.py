"""Final-review R1 fix regressions (SPEC 1.1 / ADR-010)."""
import numpy as np
import pytest

from kernelscope.core.basis import continuous_second_derivative_penalty, make_knots
from kernelscope.core.spectrum import compute_correlation_spectrum
from kernelscope.data.synthetic import get_fixture


def test_continuous_penalty_quadratic_exact():
    # K(t)=t^2 represented in spline basis approx: penalty of exact
    # quadratic coefficients should give int (2)^2 dt = 4*t_max.
    knots = make_knots(2.0, 24, dt=0.005)
    r = continuous_second_derivative_penalty(knots, 24)
    assert r.shape[1] == 24 and np.all(np.isfinite(r))
    # constant kernel -> zero second derivative
    assert np.linalg.norm(r @ np.ones(24)) < 1e-8
    # quadratic K=t^2 via Greville abscissae coefficients: int (K'')^2
    # = int 4 dt = 4*t_max = 8 (exact for cubic spline reproduction)
    # spline reproduces quadratics with coeff = t^2 + var correction;
    # use least-squares fit of t^2 on fine grid instead
    from kernelscope.core.basis import bspline_basis

    tt = np.linspace(0, 2.0, 2001)
    coeff, *_ = np.linalg.lstsq(bspline_basis(tt, knots, 24), tt**2, rcond=None)
    assert abs(np.linalg.norm(r @ coeff) ** 2 - 8.0) < 0.05


def test_spectrum_rejects_nonzero_start():
    t = np.linspace(0.1, 1.1, 101)
    with pytest.raises(ValueError, match="start at 0"):
        compute_correlation_spectrum(t, np.exp(-t))


def test_get_fixture_defensive_copy():
    a = get_fixture("KS-A-01")
    a.correlation[:] = 0.0
    b = get_fixture("KS-A-01")
    assert b.correlation[0] == 1.0
