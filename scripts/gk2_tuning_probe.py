"""G-K2 tuning/validation probe (ADR-009 default-configuration evidence).

The 12 gate 60 dB parameter groups (KS-A/B/C first four groups) are
regenerated with 6 fresh noise seeds each (72 fixtures, seed base
910000), plus a second validation seed set (base 720000). This script
evaluates the production defaults -- since ADR-009 robust GCV
alpha=1.4 with the BOOK 5.5 ||D2 a|| penalty (q=1) and minimum knot
gap 0.010*t_max (plain-GCV spec-faithful numbers are retained in
ADR-008 / reports/gk2_tuning.md) -- on both sets and
on the gate fixtures, and computes the oracle-lambda lower bound (best
achievable error over a dense lambda grid, same basis / penalty) for
each set. Writes reports/gk2_tuning.json.

Noise definition (data/synthetic.py): white Gaussian per point,
sigma = RMS(C_true) * 10^(-SNR_dB/20), C(0) kept exactly 1. At 60 dB,
sigma = 1e-3 * RMS(C_true); RMS(C_true) is 0.47..0.93 on the gate groups,
so sigma is 4.7e-4..9.3e-4 absolute on a correlation starting at 1.
"""

from __future__ import annotations

import dataclasses
import json
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from kernelscope.core.basis import bspline_basis, make_knots, second_difference_matrix  # noqa: E402
from kernelscope.core.inversion import invert_memory_kernel, relative_kernel_error  # noqa: E402
from kernelscope.core.types import InversionOptions  # noqa: E402
from kernelscope.core.volterra import build_integrated_volterra_operator, design_matrix  # noqa: E402
from kernelscope.data.synthetic import generate_fixture, list_fixture_specs  # noqa: E402

ORACLE_GRID = np.logspace(-6, 2, 161)


def oracle_error(fx, system) -> float:
    """Best relative kernel error over ORACLE_GRID, production basis/penalty."""
    options = InversionOptions()
    m = options.n_basis
    knots = make_knots(float(system.time[-1]), m, dt=system.dt)
    basis = bspline_basis(system.time, knots, m)
    x = design_matrix(system, basis)
    scales = np.linalg.norm(x, axis=0)
    scales = np.where(scales > 0, scales, 1.0)
    xs = x / scales
    penalty = second_difference_matrix(m) / scales**options.penalty_scale_exponent
    xtx, xtb, ptp = xs.T @ xs, xs.T @ system.rhs, penalty.T @ penalty
    mats = xtx[None] + (ORACLE_GRID**2)[:, None, None] * ptp[None]
    coeffs = np.einsum("lij,j->li", np.linalg.inv(mats), xtb) / scales
    kernels = coeffs @ basis.T
    errs = np.linalg.norm(kernels - fx.kernel_true, axis=1) / np.linalg.norm(fx.kernel_true)
    return float(errs.min())


def evaluate(specs) -> list[dict]:
    rows = []
    for spec in specs:
        fx = generate_fixture(spec)
        system = build_integrated_volterra_operator(fx.time, fx.correlation, synthetic=True)
        est = invert_memory_kernel(system)
        rows.append(
            {
                "fixture_id": spec.fixture_id,
                "group": spec.fixture_id.split("-s")[0].removeprefix("TUNE-").removeprefix("VAL-"),
                "seed": spec.seed,
                "relative_l2_error": relative_kernel_error(est.kernel, fx.kernel_true),
                "oracle_lambda_error": oracle_error(fx, system),
                "lambda_selected": est.lambda_selected,
                "sensitivity_diff": est.sensitivity_diff,
            }
        )
    return rows


def variant_specs(prefix: str, seed_base: int):
    specs = []
    for spec in list_fixture_specs():
        if spec.noise_snr_db != 60.0:
            continue
        for k in range(6):
            seed = seed_base + 1000 * k + int(spec.fixture_id[-6:-4]) + 100 * "ABC".index(
                spec.family[-1]
            )
            specs.append(
                dataclasses.replace(spec, fixture_id=f"{prefix}-{spec.fixture_id}-s{k}", seed=seed)
            )
    return specs


def summary(rows: list[dict]) -> dict:
    err = np.array([r["relative_l2_error"] for r in rows])
    oracle = np.array([r["oracle_lambda_error"] for r in rows])
    over = [r for r in rows if r["relative_l2_error"] > 0.05]
    return {
        "n": len(rows),
        "mean_error": float(err.mean()),
        "rms_error": float(np.sqrt(np.mean(err**2))),
        "max_error": float(err.max()),
        "n_over_5pct": int(np.sum(err > 0.05)),
        "oracle_mean_error": float(oracle.mean()),
        "oracle_max_error": float(oracle.max()),
        "oracle_n_over_5pct": int(np.sum(oracle > 0.05)),
        "over_gate_sensitivity_rejected": int(
            sum(r["sensitivity_diff"] > 0.10 for r in over)
        ),
        "sensitivity_reject_fraction": float(
            np.mean([r["sensitivity_diff"] > 0.10 for r in rows])
        ),
    }


def main() -> int:
    gate_specs = [s for s in list_fixture_specs() if s.noise_snr_db == 60.0]
    sets = {
        "tuning_seed_base_910000": evaluate(variant_specs("TUNE", 910000)),
        "validation_seed_base_720000": evaluate(variant_specs("VAL", 720000)),
        "gate_60db": evaluate(gate_specs),
    }
    out = {name: {"summary": summary(rows), "fixtures": rows} for name, rows in sets.items()}
    for name, data in out.items():
        s = data["summary"]
        print(
            f"{name:28s} mean {s['mean_error'] * 100:5.2f}% rms {s['rms_error'] * 100:5.2f}% "
            f"max {s['max_error'] * 100:5.2f}% over {s['n_over_5pct']}/{s['n']} | "
            f"oracle mean {s['oracle_mean_error'] * 100:5.2f}% max "
            f"{s['oracle_max_error'] * 100:5.2f}% over {s['oracle_n_over_5pct']} | "
            f"over-gate sens-rejected {s['over_gate_sensitivity_rejected']}/{s['n_over_5pct']} "
            f"(sens reject rate {s['sensitivity_reject_fraction'] * 100:.0f}%)"
        )
    path = pathlib.Path(__file__).resolve().parents[1] / "reports" / "gk2_tuning.json"
    path.write_text(json.dumps(out, indent=2) + "\n")
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
