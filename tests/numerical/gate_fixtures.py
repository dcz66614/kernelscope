"""Shared fixture plumbing for gate / reconstruction evidence (T007/T008).

Runs the production pipeline (validate -> Volterra operator -> inversion
-> decay gate) on synthetic fixtures, including D/E/F noise variants that
are not part of the frozen manifest: the first four parameter groups of
each rejection family at 60 dB and 40 dB with fixed seeds 64501+.
"""

from __future__ import annotations

from functools import cache

import numpy as np

from kernelscope.core.decay import diagnose_kernel
from kernelscope.core.inversion import invert_memory_kernel, relative_kernel_error
from kernelscope.core.types import DecayDecision, KernelEstimate
from kernelscope.core.validate import validate_correlation
from kernelscope.core.volterra import build_integrated_volterra_operator
from kernelscope.data.synthetic import (
    FixtureSpec,
    SyntheticFixture,
    generate_fixture,
    list_fixture_specs,
)


def rejection_noise_specs() -> list[FixtureSpec]:
    """24 rejection noise variants: KS-D/E/F groups 1-4 at 60/40 dB."""
    base = {s.fixture_id: s for s in list_fixture_specs()}
    specs: list[FixtureSpec] = []
    index = 0
    for letter in ("D", "E", "F"):
        for i in range(1, 5):
            b = base[f"KS-{letter}-{i:02d}"]
            for snr in (60.0, 40.0):
                index += 1
                specs.append(
                    FixtureSpec(
                        fixture_id=f"KS-{letter}-{i:02d}-n{int(snr)}",
                        family=b.family,
                        params=b.params,
                        seed=64500 + index,
                        t_max=b.t_max,
                        n_points=b.n_points,
                        noise_snr_db=snr,
                        expected_gate="reject",
                    )
                )
    return specs


def all_gate_specs() -> list[FixtureSpec]:
    """Frozen manifest (84) plus rejection noise variants (24) = 108."""
    return list_fixture_specs() + rejection_noise_specs()


@cache
def _run(fixture_id: str) -> tuple[SyntheticFixture, KernelEstimate, DecayDecision]:
    spec = next(s for s in all_gate_specs() if s.fixture_id == fixture_id)
    fx = generate_fixture(spec)
    data = fx.as_input()
    validation = validate_correlation(data)
    system = build_integrated_volterra_operator(
        fx.time, fx.correlation, input_sha256=data.input_sha256, synthetic=True
    )
    estimate = invert_memory_kernel(system)
    decision = diagnose_kernel(estimate, validation=validation)
    return fx, estimate, decision


def run_gate(fixture_id: str) -> tuple[SyntheticFixture, KernelEstimate, DecayDecision]:
    return _run(fixture_id)


def kernel_error(fixture_id: str) -> float:
    fx, estimate, _ = _run(fixture_id)
    return relative_kernel_error(estimate.kernel, fx.kernel_true)


@cache
def oracle_truth_5x(fixture_id: str) -> tuple[np.ndarray, np.ndarray]:
    """Independent Oracle C(t) on the 5x grid (2x/3x grids are prefixes).

    RK4 max_step=1e-3 differs from the fine-step Oracle by <=1e-11 on the
    fastest fixture families, far below the 5% reconstruction gate.
    """
    from tests.numerical.oracle_forward import oracle_correlation

    spec = next(s for s in all_gate_specs() if s.fixture_id == fixture_id)
    t = spec.dt * np.arange(5 * (spec.n_points - 1) + 1)
    return t, oracle_correlation(spec.family, spec.params, t, max_step=1e-3)
