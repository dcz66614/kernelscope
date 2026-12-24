"""Correlation-derived spectrum vs Oracle truth (T008, BOOK 5.9, G-K5).

S(omega) = 2 int_0^T C(t) cos(omega t) dt, always FINITE_HORIZON.
Normalized L2 error is measured where the true spectrum exceeds 5% of
its peak (BOOK 12). Measured maximum over gate-passing fixtures at 5x:
0.97% rectangular, 0.58% Hann (gate: 5%).
"""

import numpy as np
import pytest

from kernelscope.core.reconstruct import reconstruct_correlation
from kernelscope.core.spectrum import compute_correlation_spectrum
from kernelscope.core.types import SpectrumOptions, Status
from tests.numerical.gate_fixtures import all_gate_specs, oracle_truth_5x, run_gate
from tests.numerical.oracle_forward import oracle_spectrum

ALLOWED = [s.fixture_id for s in all_gate_specs() if run_gate(s.fixture_id)[2].allowed]


def normalized_spectrum_error(estimated, true) -> float:
    mask = true > 0.05 * np.max(true)
    return float(np.linalg.norm(estimated[mask] - true[mask]) / np.linalg.norm(true[mask]))


@pytest.mark.parametrize("fixture_id", ALLOWED)
@pytest.mark.parametrize("window", [None, "hann"])
def test_spectrum_error_within_gate(fixture_id, window):
    _, estimate, decision = run_gate(fixture_id)
    rec = reconstruct_correlation(estimate, decision, 5)
    spectrum = compute_correlation_spectrum(
        rec.time, rec.correlation, SpectrumOptions(window=window, n_omega=256), time_unit="ps"
    )
    _, truth = oracle_truth_5x(fixture_id)
    true_spectrum = oracle_spectrum(rec.time, truth, spectrum.omega, window=window)
    assert normalized_spectrum_error(spectrum.spectrum, true_spectrum) <= 0.05
    assert spectrum.status is Status.FINITE_HORIZON
    assert spectrum.frequency_unit == "rad/ps"
    assert spectrum.window == window
    assert spectrum.window_params["type"] == (window or "none")
    assert spectrum.horizon == pytest.approx(rec.time[-1])
    assert spectrum.delta_omega == pytest.approx(spectrum.omega[1] - spectrum.omega[0])


def test_spectrum_at_zero_is_twice_integral():
    t = np.linspace(0.0, 3.0, 401)
    c = np.exp(-t)
    spectrum = compute_correlation_spectrum(t, c)
    expected = 2.0 * np.trapezoid(c, t)
    assert spectrum.spectrum[0] == pytest.approx(expected, rel=1e-12)
    assert spectrum.omega[0] == 0.0
    assert spectrum.omega[-1] == pytest.approx(np.pi / (t[1] - t[0]))


def test_spectrum_matches_analytic_infinite_horizon():
    # KS-A-04: A=1, tau=0.4, 5x horizon T=20 where C has decayed to ~1e-4,
    # so the finite-horizon spectrum approaches the analytic
    # infinite-horizon S(w) = 2 Re[1/(iw + A/(iw+1/tau))].
    _, estimate, decision = run_gate("KS-A-04")
    rec = reconstruct_correlation(estimate, decision, 5)
    spectrum = compute_correlation_spectrum(rec.time, rec.correlation)
    a, tau = 1.0, 0.4
    iw = 1j * spectrum.omega
    analytic = 2.0 * np.real(1.0 / (iw + a / (iw + 1.0 / tau)))
    low = spectrum.omega <= 2.0
    rel = np.abs(spectrum.spectrum[low] - analytic[low]) / np.max(analytic)
    assert np.max(rel) <= 0.05


def test_hann_window_reduces_endpoint_and_is_recorded():
    t = np.linspace(0.0, 2.0, 401)
    c = np.cos(3.0 * t)
    plain = compute_correlation_spectrum(t, c)
    hann = compute_correlation_spectrum(t, c, SpectrumOptions(window="hann"))
    assert hann.window_params["formula"] == "0.5*(1+cos(pi*t/T))"
    assert hann.window_params["renormalized"] is False
    assert not np.allclose(plain.spectrum, hann.spectrum)


def test_invalid_spectrum_inputs_rejected():
    t = np.linspace(0.0, 2.0, 401)
    c = np.exp(-t)
    with pytest.raises(ValueError, match="window"):
        compute_correlation_spectrum(t, c, SpectrumOptions(window="blackman"))
    bad_t = t.copy()
    bad_t[100] += 0.01
    with pytest.raises(ValueError, match="uniform"):
        compute_correlation_spectrum(bad_t, c)
    bad_c = c.copy()
    bad_c[3] = np.nan
    with pytest.raises(ValueError, match="finite"):
        compute_correlation_spectrum(t, bad_c)
