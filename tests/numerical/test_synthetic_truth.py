import numpy as np
import pytest

from kernelscope.data.synthetic import (
    fixture_manifest,
    generate_fixture,
    get_fixture,
    list_fixture_specs,
)


def test_fixture_coverage():
    specs = list_fixture_specs()
    assert len(specs) >= 50
    clean = [s for s in specs if s.noise_snr_db is None]
    for family in ("KS-A", "KS-B", "KS-C", "KS-D", "KS-E", "KS-F"):
        groups = {(s.params, s.t_max) for s in clean if s.family == family}
        assert len(groups) >= 10, family
    noisy = [s for s in specs if s.noise_snr_db is not None]
    assert {s.noise_snr_db for s in noisy} == {60.0, 40.0}
    assert len({s.fixture_id for s in specs}) == len(specs)
    assert len({s.seed for s in specs}) == len(specs)


def test_manifest_fields():
    manifest = fixture_manifest()
    assert len(manifest) == len(list_fixture_specs())
    for entry in manifest:
        for key in (
            "fixture_id",
            "family",
            "params",
            "seed",
            "dt",
            "t_max",
            "noise_snr_db",
            "expected_gate",
            "kernel_true_sha256",
            "correlation_true_sha256",
        ):
            assert key in entry


@pytest.mark.parametrize("fixture_id", ["KS-A-01", "KS-B-01", "KS-C-01", "KS-D-04", "KS-E-01"])
def test_truth_initial_conditions(fixture_id):
    fx = get_fixture(fixture_id)
    assert fx.correlation_true[0] == 1.0
    # C'(0) = 0: first difference is O(dt^2), not O(dt)
    dt = fx.time[1] - fx.time[0]
    assert abs(fx.correlation_true[1] - 1.0) < 5 * dt**2 * max(1.0, abs(fx.kernel_true[0]))


def test_constant_kernel_analytic():
    fx = get_fixture("KS-D-04")  # A0 = 1 -> C(t) = cos(t)
    assert np.max(np.abs(fx.correlation_true - np.cos(fx.time))) < 1e-9
    assert np.allclose(fx.kernel_true, 1.0)


def test_single_exponential_analytic():
    # Poles of s^2 + s/tau + A = 0; C = alpha exp(r1 t) + (1-alpha) exp(r2 t),
    # C(0)=1 and C'(0)=0 fix alpha = -r2/(r1-r2).
    fx = get_fixture("KS-A-01")
    a, tau = fx.spec.params
    disc = np.sqrt(1.0 / tau**2 - 4 * a + 0j)
    r1 = (-1.0 / tau + disc) / 2
    r2 = (-1.0 / tau - disc) / 2
    alpha = -r2 / (r1 - r2)
    c_exact = np.real(alpha * np.exp(r1 * fx.time) + (1 - alpha) * np.exp(r2 * fx.time))
    assert np.max(np.abs(fx.correlation_true - c_exact)) < 1e-9


def test_integral_equation_residual():
    # Independent check: 1 - C(t) = int_0^t K(s) H(t-s) ds on the fixture grid
    # with plain trapezoid sums written here, not via production code.
    fx = get_fixture("KS-B-01")
    t, c, k = fx.time, fx.correlation_true, fx.kernel_true
    dt = t[1] - t[0]
    h = np.zeros_like(c)
    h[1:] = np.cumsum(0.5 * dt * (c[1:] + c[:-1]))
    n = len(t)
    lhs = 1.0 - c
    rhs = np.zeros(n)
    for i in range(n):
        # trapezoid over s in [0, t_i]: endpoints half weight
        integrand = k[: i + 1] * h[i::-1]
        if i >= 1:
            rhs[i] = dt * (np.sum(integrand) - 0.5 * integrand[0] - 0.5 * integrand[-1])
    # trapezoid discretization error only
    assert np.max(np.abs(lhs - rhs)) < 2e-4


def test_noise_reproducible_and_c0_fixed():
    spec = next(s for s in list_fixture_specs() if s.fixture_id == "KS-A-01-n60")
    fx1 = generate_fixture(spec)
    fx2 = generate_fixture(spec)
    assert np.max(np.abs(fx1.correlation - fx2.correlation)) <= 1e-12
    assert fx1.correlation[0] == 1.0
    resid = fx1.correlation[1:] - fx1.correlation_true[1:]
    assert fx1.noise_sigma > 0
    assert abs(np.std(resid) - fx1.noise_sigma) < 0.25 * fx1.noise_sigma
    # 60 dB definition: sigma = RMS(C_true) * 1e-3
    rms = np.sqrt(np.mean(fx1.correlation_true**2))
    assert fx1.noise_sigma == pytest.approx(rms * 1e-3, rel=1e-12)


def test_clean_fixture_has_no_noise():
    fx = get_fixture("KS-C-03")
    assert fx.noise_sigma == 0.0
    assert np.array_equal(fx.correlation, fx.correlation_true)


def test_reject_families_do_not_decay():
    # KS-D kernel is constant; KS-E kernel at t_max still near its start value.
    for fid in ("KS-D-01", "KS-D-05"):
        fx = get_fixture(fid)
        assert fx.kernel_true[-1] == fx.kernel_true[0]
    for fid in ("KS-E-01", "KS-E-04", "KS-E-10"):
        fx = get_fixture(fid)
        assert fx.kernel_true[-1] > 0.75 * fx.kernel_true[0]
