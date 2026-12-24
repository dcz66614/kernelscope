"""ADR-010 continuous-penalty probe (tuning/validation/gate/noiseless).

D2 vs int (K'')^2 dt vs (t/T)^2-weighted variant; GCV alpha=1.4
selection never uses the gate set; oracle = dense 241-point lambda grid.
"""

from __future__ import annotations

import dataclasses
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from kernelscope.core.basis import (  # noqa: E402
    bspline_basis,
    continuous_second_derivative_penalty,
    make_knots,
    second_difference_matrix,
)
from kernelscope.core.volterra import (  # noqa: E402
    build_integrated_volterra_operator,
    design_matrix,
)
from kernelscope.data.synthetic import generate_fixture, list_fixture_specs  # noqa: E402


def penalty(knots, m, mode):
    if mode == "d2":
        return second_difference_matrix(m)
    if mode == "cont":
        return continuous_second_derivative_penalty(knots, m, 0.0)
    if mode == "contw2":
        return continuous_second_derivative_penalty(knots, m, 2.0)
    raise ValueError(mode)


def eval_fixture(fx, system, mode, alpha=1.4):
    m = 24
    knots = make_knots(float(system.time[-1]), m, dt=system.dt)
    basis = bspline_basis(system.time, knots, m)
    x = design_matrix(system, basis)
    b = system.rhs
    n = b.size
    scales = np.linalg.norm(x, axis=0)
    scales = np.where(scales > 0, scales, 1.0)
    xs = x / scales
    pen = penalty(knots, m, mode) / scales

    def solve_at(lam):
        # QR of the stacked system [Xs; lam*P] (SPEC 1.1 solver rule):
        # no explicit normal-equation formation/inversion, so the
        # design condition number is not squared. tr(H) = ||Q_top||_F^2.
        stacked = np.vstack([xs, lam * pen])
        q_mat, r_mat = np.linalg.qr(stacked)
        rhs = np.concatenate([b, np.zeros(pen.shape[0])])
        a = np.linalg.solve(r_mat, q_mat.T @ rhs)
        trace = float(np.sum(q_mat[:n] ** 2))
        return a, trace

    def err_at(lam):
        a, _ = solve_at(lam)
        kernel = basis @ (a / scales)
        return np.linalg.norm(kernel - fx.kernel_true) / np.linalg.norm(fx.kernel_true)

    oracle = min(err_at(lam) for lam in np.logspace(-8, 4, 241))
    best = None
    for lam in np.logspace(-10, 3, 31):
        a, trace = solve_at(lam)
        resid = b - xs @ a
        denom = 1 - alpha * trace / n
        gcv = (resid @ resid / n) / denom**2 if denom > 0 else np.inf
        if best is None or gcv < best[0]:
            kernel = basis @ (a / scales)
            err = np.linalg.norm(kernel - fx.kernel_true) / np.linalg.norm(
                fx.kernel_true
            )
            best = (gcv, err)
    return best[1], oracle


def variant_specs(prefix, seed_base):
    out = []
    for spec in list_fixture_specs():
        if spec.noise_snr_db != 60.0:
            continue
        for k in range(6):
            seed = (
                seed_base
                + 1000 * k
                + int(spec.fixture_id[-6:-4])
                + 100 * "ABC".index(spec.family[-1])
            )
            out.append(
                dataclasses.replace(
                    spec, fixture_id=f"{prefix}-{spec.fixture_id}-s{k}", seed=seed
                )
            )
    return out


def load(specs):
    pairs = []
    for spec in specs:
        fx = generate_fixture(spec)
        system = build_integrated_volterra_operator(
            fx.time, fx.correlation, synthetic=True
        )
        pairs.append((fx, system))
    return pairs


def main():
    sets = {
        "tuning": load(variant_specs("TUNE", 910000)),
        "validation": load(variant_specs("VAL", 720000)),
        "gate": load([s for s in list_fixture_specs() if s.noise_snr_db == 60.0]),
        "noiselessABC": load(
            [
                s
                for s in list_fixture_specs()
                if s.noise_snr_db is None and s.family[-1] in "ABC"
            ]
        ),
    }
    for mode in ("d2", "cont", "contw2"):
        for name, pairs in sets.items():
            results = np.array(
                [eval_fixture(fx, system, mode) for fx, system in pairs]
            )
            errs, oracles = results[:, 0], results[:, 1]
            print(
                f"{mode:8s} {name:12s} n={len(errs)} mean {errs.mean() * 100:5.2f}% "
                f"max {errs.max() * 100:6.2f}% over5 {np.sum(errs > 0.05)}/{len(errs)} | "
                f"oracle mean {oracles.mean() * 100:5.2f}% "
                f"max {oracles.max() * 100:6.2f}% over {np.sum(oracles > 0.05)}",
                flush=True,
            )


if __name__ == "__main__":
    main()
