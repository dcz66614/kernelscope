"""Deterministic synthetic fixtures with independent ODE truth (BOOK 11).

Truth generation uses auxiliary-state ODEs integrated with solve_ivp at high
precision. It never calls the production inversion code.

Families:
  KS-A single exponential        K = A exp(-t/tau)
  KS-B double exponential        K = A1 exp(-t/tau1) + A2 exp(-t/tau2)
  KS-C damped oscillation        K = A exp(-gamma t) cos(omega t)
  KS-D constant (non-decaying)   K = A0
  KS-E long memory               single exponential, tau >> observation window
  KS-F ill-conditioned           near-cancellation / near-equal timescales

Noise: white Gaussian, sigma = RMS(C_true) * 10^(-SNR_dB/20), drawn from
numpy Generator(PCG64(seed)); C(0) is kept exactly 1 (BOOK 11.2).

Fixture parameter calibration (ADR-007): BOOK 11 freezes the parameter
families, not the concrete values. KS-C gamma/window are chosen so the
true kernel envelope really decays inside the window (gamma * t_max in
[5.1, 5.5]); KS-F near-cancellation timescales are comparable to the
window (tau1 / t_max >= 1.1 for the cancelling pairs) so the net kernel
has not decayed to the frozen 5% envelope by the deadline. Gate
thresholds, equations and noise definitions are unchanged. The
pre-calibration parameters and their measured outcomes (KS-C clean
0/10 allowed, KS-F clean 10/10 allowed) are retained in
reports/archive_pre_calibration/.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from functools import cache

import numpy as np
from scipy.integrate import solve_ivp

from kernelscope.core.types import CorrelationInput

# (params, t_max, n_points) per family; params meaning depends on family.
_A = [
    ((1.0, 0.2), 2.0, 401),  # BOOK 11.3 example parameters
    ((2.0, 0.1), 2.0, 401),
    ((0.5, 0.5), 4.0, 401),
    ((1.0, 0.4), 4.0, 512),
    ((3.0, 0.15), 2.5, 401),
    ((0.8, 0.3), 3.0, 401),
    ((1.5, 0.25), 3.0, 401),
    ((4.0, 0.4), 4.0, 401),
    ((0.6, 0.12), 1.5, 256),
    ((2.5, 0.6), 5.0, 401),
]
_B = [
    ((1.0, 0.1, 0.5, 0.6), 3.0, 401),
    ((2.0, 0.05, 0.3, 0.4), 2.0, 401),
    ((1.5, 0.15, 0.8, 0.8), 4.0, 401),
    ((3.0, 0.08, 1.0, 0.5), 3.0, 512),
    ((0.8, 0.2, 0.4, 1.0), 5.0, 401),
    ((2.5, 0.12, 0.6, 0.45), 3.0, 401),
    ((1.0, 0.07, 1.0, 0.35), 2.5, 401),
    ((4.0, 0.1, 1.0, 0.3), 2.0, 401),
    ((0.6, 0.25, 0.3, 0.9), 4.5, 401),
    ((1.8, 0.18, 0.9, 0.7), 4.0, 401),
]
# KS-C calibration (ADR-007): gamma * t_max in [5.1, 5.5] for every group
# (pre-calibration: 1.5-4.0, true tail envelope 3.3-27% of max, 0/10 allowed).
# Analytic basis: envelope E(t) ~ (A/sqrt(2)) exp(-gamma t), max envelope
# ~0.6 A, so tail RMS <= 5% needs exp(-0.8 gamma t_max) <~ 0.03, i.e.
# gamma t_max >~ 4.4, and the sustained-below-5% time gamma t ~ 3.2 lands
# at ~0.59 t_max for gamma t_max = 5.4 (deadline: 0.80 t_max). A and omega
# are unchanged from the pre-calibration table; gamma is raised and the
# window extended modestly where needed (window-only extension dilutes
# B-spline resolution and raised clean error above 5% in probes).
_C = [
    ((1.5, 1.6, 6.0), 3.4, 401),
    ((1.0, 1.0, 4.0), 5.4, 401),
    ((3.0, 1.9, 10.0), 2.75, 401),
    ((2.0, 1.2, 5.0), 4.5, 512),
    ((4.0, 1.8, 8.0), 3.0, 401),
    ((1.2, 1.7, 7.0), 3.0, 401),
    ((2.5, 2.2, 9.0), 2.5, 401),
    ((0.8, 0.9, 3.0), 6.0, 401),
    ((5.0, 2.7, 12.0), 2.0, 401),
    ((1.8, 1.55, 5.5), 3.5, 401),
]
_D = [
    ((0.1,), 3.0, 401),
    ((0.25,), 3.0, 401),
    ((0.5,), 2.0, 401),
    ((1.0,), 2.0, 401),
    ((2.0,), 2.0, 401),
    ((0.05,), 4.0, 401),
    ((0.75,), 2.5, 401),
    ((1.5,), 2.0, 401),
    ((3.0,), 1.5, 401),
    ((0.4,), 3.0, 401),
]
_E = [  # (A, tau) with tau >> t_max
    ((1.0, 10.0), 2.0, 401),
    ((0.5, 8.0), 2.0, 401),
    ((2.0, 15.0), 3.0, 401),
    ((1.0, 20.0), 4.0, 401),
    ((0.3, 6.0), 1.5, 401),
    ((1.5, 12.0), 2.5, 401),
    ((0.8, 25.0), 5.0, 401),
    ((3.0, 18.0), 3.0, 401),
    ((0.4, 9.0), 3.0, 401),
    ((1.2, 30.0), 4.0, 401),
]
# KS-F calibration (ADR-007): amplitudes and tau2/tau1 ratios are unchanged
# from the pre-calibration table; both timescales are scaled up so
# tau1 / t_max >= 1.1 for the near-cancelling pairs (0.55-0.60 for the
# same-sign near-equal pairs, whose net kernel is ~2A exp(-t/tau)). The
# components then decay by only exp(-t_max/tau1) >= 0.40 across the window
# and the net kernel's true tail RMS is 7.9-25.2% of its max envelope, so
# the frozen decay checks (tail RMS, decay deadline) genuinely reject.
# Clean condition/sensitivity cannot be made to fire for this family:
# probes with amplitudes scaled x500 and tau down to dt kept sensitivity
# <= 0.25% and cond <= 9.1e4, because the net kernel is identifiable from
# exact data and the column-normalized design condition number is bounded
# by the grid/basis (ADR-007). With 60/40 dB noise the sensitivity check
# does fire for this family.
_F = [  # (A1, tau1, A2, tau2): near-cancellation or near-equal timescales
    ((2.0, 2.4, -1.9, 2.52), 2.0, 401),
    ((3.0, 3.6, -2.85, 3.84), 2.5, 401),
    ((1.5, 3.3, -1.4, 3.52), 3.0, 401),
    ((4.0, 2.4, -3.8, 2.52), 2.0, 401),
    ((2.5, 3.3, -2.3, 3.56), 3.0, 401),
    ((1.0, 1.2, 1.0, 1.26), 2.0, 401),
    ((2.0, 1.1, 2.0, 1.16), 2.0, 401),
    ((1.5, 2.4, 1.5, 2.52), 4.0, 401),
    ((5.0, 2.6, -4.7, 2.82), 2.0, 401),
    ((1.0, 5.0, -0.95, 5.3), 4.0, 401),
]

_FAMILIES = {"A": _A, "B": _B, "C": _C, "D": _D, "E": _E, "F": _F}
_PARAM_NAMES = {
    "A": ("A", "tau"),
    "B": ("A1", "tau1", "A2", "tau2"),
    "C": ("A", "gamma", "omega"),
    "D": ("A0",),
    "E": ("A", "tau"),
    "F": ("A1", "tau1", "A2", "tau2"),
}
_EXPECTED_GATE = {
    "A": "allow",
    "B": "allow",
    "C": "allow",
    "D": "reject",
    "E": "reject",
    "F": "reject",
}


@dataclass(frozen=True)
class FixtureSpec:
    fixture_id: str
    family: str  # "KS-A" .. "KS-F"
    params: tuple[float, ...]
    seed: int
    t_max: float
    n_points: int
    noise_snr_db: float | None = None
    expected_gate: str = "allow"

    @property
    def dt(self) -> float:
        return self.t_max / (self.n_points - 1)

    def param_dict(self) -> dict[str, float]:
        names = _PARAM_NAMES[self.family[-1]]
        return dict(zip(names, self.params, strict=True))


@dataclass
class SyntheticFixture:
    spec: FixtureSpec
    time: np.ndarray
    correlation: np.ndarray  # observed (noisy if noise_snr_db set)
    correlation_true: np.ndarray
    kernel_true: np.ndarray
    noise_sigma: float = 0.0

    def as_input(self, *, assumption_confirmed: bool = True) -> CorrelationInput:
        return CorrelationInput(
            time=self.time.copy(),
            correlation=self.correlation.copy(),
            time_unit="ps",
            synthetic=True,
            seed=self.spec.seed,
            source_name=self.spec.fixture_id,
            assumption_confirmed=assumption_confirmed,
            observable="synthetic_scalar",
        )

    def manifest_entry(self) -> dict:
        def sha(a: np.ndarray) -> str:
            return hashlib.sha256(np.ascontiguousarray(a, dtype=np.float64).tobytes()).hexdigest()

        return {
            "fixture_id": self.spec.fixture_id,
            "family": self.spec.family,
            "params": self.spec.param_dict(),
            "seed": self.spec.seed,
            "dt": self.spec.dt,
            "t_max": self.spec.t_max,
            "n_points": self.spec.n_points,
            "noise_snr_db": self.spec.noise_snr_db,
            "noise_sigma": self.noise_sigma,
            "expected_gate": self.spec.expected_gate,
            "kernel_true_sha256": sha(self.kernel_true),
            "correlation_true_sha256": sha(self.correlation_true),
            "correlation_sha256": sha(self.correlation),
        }


def list_fixture_specs() -> list[FixtureSpec]:
    """All fixture specs: >=10 parameter groups per family, plus noise variants."""
    specs: list[FixtureSpec] = []
    index = 0
    for letter, rows in _FAMILIES.items():
        for i, (params, t_max, n) in enumerate(rows):
            index += 1
            specs.append(
                FixtureSpec(
                    fixture_id=f"KS-{letter}-{i + 1:02d}",
                    family=f"KS-{letter}",
                    params=tuple(float(p) for p in params),
                    seed=64000 + index,
                    t_max=t_max,
                    n_points=n,
                    expected_gate=_EXPECTED_GATE[letter],
                )
            )
    # Noise variants: first four parameter groups of A/B/C at 60 dB and 40 dB.
    for letter in ("A", "B", "C"):
        for i, (params, t_max, n) in enumerate(_FAMILIES[letter][:4]):
            for snr in (60.0, 40.0):
                index += 1
                specs.append(
                    FixtureSpec(
                        fixture_id=f"KS-{letter}-{i + 1:02d}-n{int(snr)}",
                        family=f"KS-{letter}",
                        params=tuple(float(p) for p in params),
                        seed=64000 + index,
                        t_max=t_max,
                        n_points=n,
                        noise_snr_db=snr,
                        expected_gate="allow_or_reject_unstable",
                    )
                )
    return specs


def kernel_true_values(family: str, params: tuple[float, ...], t: np.ndarray) -> np.ndarray:
    letter = family[-1]
    if letter in ("A", "E"):
        a, tau = params
        return a * np.exp(-t / tau)
    if letter in ("B", "F"):
        a1, tau1, a2, tau2 = params
        return a1 * np.exp(-t / tau1) + a2 * np.exp(-t / tau2)
    if letter == "C":
        a, gamma, omega = params
        return a * np.exp(-gamma * t) * np.cos(omega * t)
    if letter == "D":
        return np.full_like(t, params[0])
    raise ValueError(f"unknown family {family!r}")


def _rhs(family: str, params: tuple[float, ...]):
    letter = family[-1]
    if letter in ("A", "E"):
        a, tau = params

        def f(_t, y):
            c, q = y
            return [-q, a * c - q / tau]

        return f, [1.0, 0.0]
    if letter in ("B", "F"):
        a1, tau1, a2, tau2 = params

        def f(_t, y):
            c, q1, q2 = y
            return [-q1 - q2, a1 * c - q1 / tau1, a2 * c - q2 / tau2]

        return f, [1.0, 0.0, 0.0]
    if letter == "C":
        a, gamma, omega = params

        def f(_t, y):
            c, q, r = y
            return [-q, a * c - gamma * q - omega * r, omega * q - gamma * r]

        return f, [1.0, 0.0, 0.0]
    if letter == "D":
        (a0,) = params

        def f(_t, y):
            c, q = y
            return [-q, a0 * c]

        return f, [1.0, 0.0]
    raise ValueError(f"unknown family {family!r}")


def generate_fixture(spec: FixtureSpec) -> SyntheticFixture:
    t = np.linspace(0.0, spec.t_max, spec.n_points)
    rhs, y0 = _rhs(spec.family, spec.params)
    sol = solve_ivp(
        rhs,
        (0.0, spec.t_max),
        y0,
        method="DOP853",
        t_eval=t,
        rtol=1e-12,
        atol=1e-14,
    )
    if not sol.success:
        raise RuntimeError(f"truth ODE failed for {spec.fixture_id}: {sol.message}")
    c_true = sol.y[0].copy()
    c_true[0] = 1.0
    k_true = kernel_true_values(spec.family, spec.params, t)
    observed = c_true.copy()
    sigma = 0.0
    if spec.noise_snr_db is not None:
        sigma = float(np.sqrt(np.mean(c_true**2)) * 10.0 ** (-spec.noise_snr_db / 20.0))
        rng = np.random.Generator(np.random.PCG64(spec.seed))
        observed = c_true + rng.normal(0.0, sigma, size=t.size)
        observed[0] = 1.0
    return SyntheticFixture(
        spec=spec,
        time=t,
        correlation=observed,
        correlation_true=c_true,
        kernel_true=k_true,
        noise_sigma=sigma,
    )


@cache
def _cached_fixture(fixture_id: str) -> SyntheticFixture:
    for spec in list_fixture_specs():
        if spec.fixture_id == fixture_id:
            return generate_fixture(spec)
    raise KeyError(fixture_id)


def get_fixture(fixture_id: str) -> SyntheticFixture:
    fx = _cached_fixture(fixture_id)
    return SyntheticFixture(
        spec=fx.spec,
        time=fx.time.copy(),
        correlation=fx.correlation.copy(),
        correlation_true=fx.correlation_true.copy(),
        kernel_true=fx.kernel_true.copy(),
        noise_sigma=fx.noise_sigma,
    )


def fixture_manifest() -> list[dict]:
    return [generate_fixture(spec).manifest_entry() for spec in list_fixture_specs()]
