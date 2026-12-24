"""KernelScope reproduction / evidence script (PLAN T006-T008, T011).

Modes:
  --oracle-only    Independent Oracle vs synthetic truth for every fixture
                   (3 decaying families KS-A/B/C + 3 rejection families
                   KS-D/E/F). Writes reports/T006_oracle.json.
  --decay-gate     Decay-gate decisions for all 84 manifest fixtures plus
                   24 KS-D/E/F noise variants. Writes
                   reports/T007_decay_gate.json and .md.
  --reconstruction Reconstruction RMSE + spectrum error vs Oracle truth
                   for gate-passing fixtures at 2x/3x/5x. Writes
                   reports/T008_reconstruction.json and .md.
  (no flag)        Full gate summary G-K1..G-K10 over all 108 gate
                   fixtures (T011). Writes reports/T011_gate_summary.json
                   and .md, reports/repro_p064.json,
                   reports/T011_performance.json and
                   reports/T012_privacy_offline.txt.
  --performance    512-point 5x pipeline P95 + peak RSS (isolated
                   process). Writes reports/T011_performance.json.
  --offline-check  Offline start/run/export in a network namespace
                   (G-K10). Writes reports/T012_privacy_offline.txt.

Gate outcomes are reported as measured, never masked: the full mode
exits non-zero while any gate FAILs (currently G-K2, archived FAIL
under SPEC 1.1 / ADR-010; final review R2 FINAL_VERDICT: FAIL).
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from kernelscope.data.synthetic import generate_fixture, list_fixture_specs  # noqa: E402
from tests.numerical.oracle_forward import (  # noqa: E402
    analytic_correlation,
    explicit_integrated_residual,
    oracle_correlation,
    oracle_kernel,
)

ORACLE_TOL = 1e-6  # RK4 (h<=2.5e-4) vs DOP853 truth agreement bound


def run_oracle() -> int:
    rows = []
    for spec in list_fixture_specs():
        fx = generate_fixture(spec)
        c_oracle = oracle_correlation(spec.family, spec.params, fx.time)
        k_oracle = oracle_kernel(spec.family, spec.params, fx.time)
        c_analytic = analytic_correlation(spec.family, spec.params, fx.time)
        row = {
            "fixture_id": spec.fixture_id,
            "family": spec.family,
            "params": spec.param_dict(),
            "seed": spec.seed,
            "t_max": spec.t_max,
            "n_points": spec.n_points,
            "noise_snr_db": spec.noise_snr_db,
            "expected_gate": spec.expected_gate,
            "max_abs_correlation_diff": float(abs(c_oracle - fx.correlation_true).max()),
            "max_abs_kernel_diff": float(abs(k_oracle - fx.kernel_true).max()),
            "max_abs_analytic_diff": (
                float(abs(c_analytic - fx.correlation_true).max())
                if c_analytic is not None
                else None
            ),
            "integrated_equation_residual": explicit_integrated_residual(
                fx.time, fx.correlation_true, fx.kernel_true
            ),
        }
        rows.append(row)
        print(
            f"{spec.fixture_id:16s} dC={row['max_abs_correlation_diff']:.3g} "
            f"dK={row['max_abs_kernel_diff']:.3g} "
            f"resid={row['integrated_equation_residual']:.3g}"
        )
    families = sorted({r["family"] for r in rows})
    summary = {
        "n_fixtures": len(rows),
        "families": families,
        "decaying_families": [f for f in families if f in ("KS-A", "KS-B", "KS-C")],
        "rejection_families": [f for f in families if f in ("KS-D", "KS-E", "KS-F")],
        "max_abs_correlation_diff": max(r["max_abs_correlation_diff"] for r in rows),
        "max_abs_kernel_diff": max(r["max_abs_kernel_diff"] for r in rows),
        "max_abs_analytic_diff": max(
            r["max_abs_analytic_diff"] for r in rows if r["max_abs_analytic_diff"] is not None
        ),
        "max_integrated_equation_residual": max(r["integrated_equation_residual"] for r in rows),
        "oracle_tolerance": ORACLE_TOL,
        "oracle_method": (
            "explicit fixed-step RK4 (h<=2.5e-4) on auxiliary-state ODEs; "
            "closed-form C(t) for KS-A/KS-D/KS-E; explicit trapezoid "
            "integrated-equation residual; no kernelscope imports"
        ),
    }
    summary["pass"] = (
        summary["max_abs_correlation_diff"] <= ORACLE_TOL
        and summary["max_abs_kernel_diff"] <= ORACLE_TOL
        and summary["max_abs_analytic_diff"] <= ORACLE_TOL
        and len(summary["decaying_families"]) >= 3
        and len(summary["rejection_families"]) >= 2
    )
    print(json.dumps(summary, indent=2))
    out = ROOT / "reports" / "T006_oracle.json"
    out.write_text(json.dumps({"summary": summary, "fixtures": rows}, indent=2) + "\n")
    print(f"wrote {out}")
    return 0 if summary["pass"] else 1


def run_decay_gate() -> int:
    from collections import Counter

    from kernelscope.core.diagnostics import decay_metrics
    from kernelscope.core.inversion import relative_kernel_error
    from kernelscope.core.types import DiagnosticsOptions
    from tests.numerical.gate_fixtures import all_gate_specs, run_gate

    rows = []
    for spec in all_gate_specs():
        fx, estimate, decision = run_gate(spec.fixture_id)
        true_metrics = decay_metrics(fx.time, fx.kernel_true, DiagnosticsOptions())
        row = {
            "fixture_id": spec.fixture_id,
            "family": spec.family,
            "noise_snr_db": spec.noise_snr_db,
            "expected_gate": spec.expected_gate,
            "status": decision.status.value,
            "allowed": decision.allowed,
            "checks": decision.checks,
            "check_values": decision.check_values,
            "thresholds": decision.thresholds,
            "kernel_relative_l2_error": relative_kernel_error(estimate.kernel, fx.kernel_true),
            "params": spec.param_dict(),
            "t_max": spec.t_max,
            "true_tail_ratio": true_metrics.tail_ratio,
            "true_decay_time": true_metrics.decay_time,
            "lambda_selected": estimate.lambda_selected,
            "effective_rank": decision.effective_rank,
            "envelope_window": decision.envelope_window,
            "reasons": list(decision.reasons),
        }
        rows.append(row)
        print(
            f"{spec.fixture_id:16s} {decision.status.value:34s} "
            f"err={row['kernel_relative_l2_error'] * 100:.2f}%"
        )

    def subset(predicate):
        return [r for r in rows if predicate(r)]

    def allow_rate(selected):
        return {
            "allowed": sum(r["allowed"] for r in selected),
            "n": len(selected),
            "allowed_ids": [r["fixture_id"] for r in selected if r["allowed"]],
        }

    clean = lambda r: r["noise_snr_db"] is None  # noqa: E731
    # Post-calibration (ADR-007) the rejection set is every KS-D/E/F
    # fixture, clean and noisy: 30 clean + 24 noise variants = 54.
    rejection_set = subset(lambda r: r["family"] in ("KS-D", "KS-E", "KS-F"))
    summary = {
        "n_fixtures": len(rows),
        "status_counts": dict(Counter(r["status"] for r in rows)),
        "check_failure_counts": {
            key: sum(not r["checks"][key] for r in rows) for key in rows[0]["checks"]
        },
        "clean_KS_AB": allow_rate(subset(lambda r: clean(r) and r["family"] in ("KS-A", "KS-B"))),
        "clean_KS_C": allow_rate(subset(lambda r: clean(r) and r["family"] == "KS-C")),
        "clean_KS_ABC_qualified": allow_rate(
            subset(lambda r: clean(r) and r["family"] in ("KS-A", "KS-B", "KS-C"))
        ),
        "noise60_KS_ABC": allow_rate(
            subset(lambda r: r["noise_snr_db"] == 60.0 and r["family"] in ("KS-A", "KS-B", "KS-C"))
        ),
        "noise40_KS_ABC": allow_rate(
            subset(lambda r: r["noise_snr_db"] == 40.0 and r["family"] in ("KS-A", "KS-B", "KS-C"))
        ),
        "rejection_set_DEF_all": {
            **allow_rate(rejection_set),
            "false_allows": sum(r["allowed"] for r in rejection_set),
        },
        "clean_KS_F": allow_rate(subset(lambda r: clean(r) and r["family"] == "KS-F")),
        "noise_KS_F": allow_rate(
            subset(lambda r: r["family"] == "KS-F" and r["noise_snr_db"] is not None)
        ),
        "notes": [
            "Frozen BOOK 5.5-5.7 thresholds applied unchanged.",
            "Fixture parameters calibrated per ADR-007 (BOOK 11 freezes "
            "parameter families, not values); pre-calibration evidence "
            "(KS-C clean 0/10, KS-F clean 10/10 allowed) is retained in "
            "reports/archive_pre_calibration/.",
            "KS-C clean: gamma*t_max in [5.1, 5.5], true tail envelope "
            "~1% of max, decay start ~0.56-0.65 of window.",
            "KS-F clean: near-cancellation timescales comparable to the "
            "window; rejected by the frozen decay checks (tail RMS / "
            "decay deadline). Clean condition/sensitivity do not fire "
            "for this family (ADR-007 probe evidence); with noise the "
            "sensitivity check fires.",
            "60 dB allow rate is sensitivity-limited; the sensitivity "
            "flag is not selective (see reports/gk2_tuning.md).",
        ],
    }
    print(json.dumps(summary, indent=2))
    out = ROOT / "reports" / "T007_decay_gate.json"
    out.write_text(json.dumps({"summary": summary, "fixtures": rows}, indent=2) + "\n")
    print(f"wrote {out}")
    md = ROOT / "reports" / "T007_decay_gate.md"
    md.write_text(_decay_gate_markdown(summary, rows))
    print(f"wrote {md}")
    return 0 if summary["rejection_set_DEF_all"]["false_allows"] == 0 else 1


def _decay_gate_markdown(summary: dict, rows: list[dict]) -> str:
    lines = [
        "# T007 decay-gate report",
        "",
        "Frozen BOOK 5.5-5.7 thresholds, applied unchanged. Regenerate with",
        "`python scripts/repro_p064.py --decay-gate` (full data:",
        "`reports/T007_decay_gate.json`).",
        "",
        "## Allow rates (measured)",
        "",
        "| set | allowed |",
        "|---|---:|",
    ]
    for key in (
        "clean_KS_AB",
        "clean_KS_C",
        "clean_KS_ABC_qualified",
        "noise60_KS_ABC",
        "noise40_KS_ABC",
        "rejection_set_DEF_all",
        "clean_KS_F",
        "noise_KS_F",
    ):
        entry = summary[key]
        lines.append(f"| {key} | {entry['allowed']}/{entry['n']} |")
    lines += ["", "## Notes", ""]
    lines += [f"- {note}" for note in summary["notes"]]
    lines += [
        "",
        "## Per-fixture decisions",
        "",
        "| fixture | status | kernel err | tail ratio | decay t | slope | sens | cond |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        v = r["check_values"]
        decay_t = "n/a" if v["decay_deadline"] is None else f"{v['decay_deadline']:.3g}"
        lines.append(
            f"| {r['fixture_id']} | {r['status']} | "
            f"{r['kernel_relative_l2_error'] * 100:.2f}% | {v['tail_rms'] * 100:.2f}% | "
            f"{decay_t} | {v['tail_slope']:.3g} | {v['sensitivity'] * 100:.2f}% | "
            f"{v['condition']:.3g} |"
        )
    return "\n".join(lines) + "\n"


def run_reconstruction() -> int:
    import numpy as np

    from kernelscope.core.reconstruct import reconstruct_correlation
    from kernelscope.core.spectrum import compute_correlation_spectrum
    from kernelscope.core.types import SpectrumOptions
    from tests.numerical.gate_fixtures import all_gate_specs, oracle_truth_5x, run_gate
    from tests.numerical.oracle_forward import oracle_spectrum

    rows = []
    for spec in all_gate_specs():
        fx, estimate, decision = run_gate(spec.fixture_id)
        if not decision.allowed:
            continue
        _, truth5 = oracle_truth_5x(spec.fixture_id)
        row = {
            "fixture_id": spec.fixture_id,
            "family": spec.family,
            "noise_snr_db": spec.noise_snr_db,
            "horizons": {},
        }
        for factor in (2, 3, 5):
            rec = reconstruct_correlation(estimate, decision, factor)
            truth = truth5[: rec.time.size]
            extrapolation = rec.time > spec.t_max
            row["horizons"][f"{factor}x"] = {
                "status": rec.status.value,
                "rmse_full": float(np.sqrt(np.mean((rec.correlation - truth) ** 2))),
                "rmse_extrapolation": float(
                    np.sqrt(np.mean((rec.correlation[extrapolation] - truth[extrapolation]) ** 2))
                ),
                "end_amplitude": rec.end_amplitude,
                "kernel_support_time": rec.kernel_support_time,
                "taper_start_time": rec.taper_start_time,
            }
        rec = reconstruct_correlation(estimate, decision, 5)
        for label, window in (("rectangular", None), ("hann", "hann")):
            spectrum = compute_correlation_spectrum(
                rec.time, rec.correlation, SpectrumOptions(window=window)
            )
            true_spectrum = oracle_spectrum(rec.time, truth5, spectrum.omega, window=window)
            mask = true_spectrum > 0.05 * np.max(true_spectrum)
            row[f"spectrum_error_{label}"] = float(
                np.linalg.norm(spectrum.spectrum[mask] - true_spectrum[mask])
                / np.linalg.norm(true_spectrum[mask])
            )
        rows.append(row)
        rmse5 = row["horizons"]["5x"]["rmse_extrapolation"] * 100
        print(
            f"{spec.fixture_id:16s} rmse5x_ext={rmse5:.3f}% "
            f"spec={row['spectrum_error_rectangular'] * 100:.3f}% "
            f"hann={row['spectrum_error_hann'] * 100:.3f}%"
        )
    summary = {
        "n_gate_passing": len(rows),
        "gate_rmse": 0.05,
        "gate_spectrum_error": 0.05,
        "max_rmse_full": {
            f"{f}x": max(r["horizons"][f"{f}x"]["rmse_full"] for r in rows) for f in (2, 3, 5)
        },
        "max_rmse_extrapolation": {
            f"{f}x": max(r["horizons"][f"{f}x"]["rmse_extrapolation"] for r in rows)
            for f in (2, 3, 5)
        },
        "max_spectrum_error_rectangular": max(r["spectrum_error_rectangular"] for r in rows),
        "max_spectrum_error_hann": max(r["spectrum_error_hann"] for r in rows),
        "truth": "independent Oracle RK4 auxiliary-state ODE extended to 5x "
        "(tests/numerical/oracle_forward.py)",
        "method": "BDF2 + trapezoid convolution, finite-support kernel "
        "(T_K=t_max, cosine taper over final 10%)",
    }
    summary["pass"] = (
        all(v <= 0.05 for v in summary["max_rmse_extrapolation"].values())
        and summary["max_spectrum_error_rectangular"] <= 0.05
        and summary["max_spectrum_error_hann"] <= 0.05
    )
    print(json.dumps(summary, indent=2))
    out = ROOT / "reports" / "T008_reconstruction.json"
    out.write_text(json.dumps({"summary": summary, "fixtures": rows}, indent=2) + "\n")
    print(f"wrote {out}")
    lines = [
        "# T008 reconstruction + spectrum report",
        "",
        "Gate-passing fixtures only; truth is the independent Oracle extended",
        "to 5x. Regenerate with `python scripts/repro_p064.py --reconstruction`",
        "(full data: `reports/T008_reconstruction.json`). Gates: RMSE <= 5%",
        "(G-K4), spectrum normalized L2 error <= 5% where true spectrum",
        "exceeds 5% of peak (G-K5).",
        "",
        "| fixture | RMSE 2x ext | RMSE 3x ext | RMSE 5x ext | spectrum | spectrum Hann |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        h = r["horizons"]
        lines.append(
            f"| {r['fixture_id']} | {h['2x']['rmse_extrapolation'] * 100:.3f}% | "
            f"{h['3x']['rmse_extrapolation'] * 100:.3f}% | "
            f"{h['5x']['rmse_extrapolation'] * 100:.3f}% | "
            f"{r['spectrum_error_rectangular'] * 100:.3f}% | "
            f"{r['spectrum_error_hann'] * 100:.3f}% |"
        )
    md = ROOT / "reports" / "T008_reconstruction.md"
    md.write_text("\n".join(lines) + "\n")
    print(f"wrote {md}")
    return 0 if summary["pass"] else 1


# ---------------------------------------------------------------------------
# T011: full gate summary (G-K1..G-K10), performance, offline check
# ---------------------------------------------------------------------------

def _gate_rows() -> list[dict]:
    """Per-fixture measured quantities for every gate fixture (108)."""
    from kernelscope.core.diagnostics import decay_metrics
    from kernelscope.core.inversion import relative_kernel_error
    from kernelscope.core.types import DiagnosticsOptions
    from tests.numerical.gate_fixtures import all_gate_specs, run_gate

    rows = []
    for spec in all_gate_specs():
        fx, estimate, decision = run_gate(spec.fixture_id)
        true_metrics = decay_metrics(fx.time, fx.kernel_true, DiagnosticsOptions())
        rows.append(
            {
                "fixture_id": spec.fixture_id,
                "family": spec.family,
                "noise_snr_db": spec.noise_snr_db,
                "expected_gate": spec.expected_gate,
                "status": decision.status.value,
                "allowed": decision.allowed,
                "checks": decision.checks,
                "kernel_relative_l2_error": relative_kernel_error(
                    estimate.kernel, fx.kernel_true
                ),
                "condition_number": estimate.condition_number,
                "sensitivity_diff": estimate.sensitivity_diff,
                "tail_ratio": decision.tail_ratio,
                "true_tail_ratio": true_metrics.tail_ratio,
                "decay_time": decision.decay_time,
            }
        )
    return rows


def _volterra_oracle_max_diff() -> float:
    """G-K7: explicit double-loop Volterra matrix vs production (BOOK 5.4)."""
    import numpy as np

    from kernelscope.core.volterra import build_integrated_volterra_operator

    worst = 0.0
    for n, dt in ((8, 0.1), (33, 0.02), (65, 0.005)):
        rng = np.random.Generator(np.random.PCG64(7))
        t = np.arange(n) * dt
        c = np.exp(-t) + 0.01 * rng.normal(size=n)
        c[0] = 1.0
        h = np.zeros(n)
        for i in range(n):
            total = 0.0
            for m in range(i + 1):
                w = 0.5 if m in (0, i) else 1.0
                if i == 0:
                    w = 0.0
                total += w * c[m]
            h[i] = dt * total
        a = np.zeros((n, n))
        for i in range(n):
            for j in range(n):
                if j < i:
                    a[i, j] = dt * (0.5 if j == 0 else 1.0) * h[i - j]
        system = build_integrated_volterra_operator(t, c)
        worst = max(
            worst,
            float(np.max(np.abs(system.integrated - h))),
            float(np.max(np.abs(system.convolution - a))),
            float(np.max(np.abs(system.rhs - (1.0 - c)))),
        )
    return worst


def _reproducibility_max_diff() -> dict:
    """G-K8: same-seed regeneration + inversion, fresh objects each time."""
    import numpy as np

    from kernelscope.core.inversion import invert_memory_kernel
    from kernelscope.core.volterra import build_integrated_volterra_operator
    from kernelscope.data.synthetic import generate_fixture, list_fixture_specs

    specs = {s.fixture_id: s for s in list_fixture_specs()}
    out = {}
    for fixture_id in (
        "KS-A-01", "KS-A-02-n60", "KS-B-01", "KS-B-02-n60",
        "KS-C-01", "KS-C-01-n60", "KS-D-01", "KS-D-02",
        "KS-E-01", "KS-E-02", "KS-F-01", "KS-F-02",
    ):  # G-K8 expanded sample: 12 fixtures, all families (R1 P3)
        kernels, correlations = [], []
        for _ in range(2):
            fx = generate_fixture(specs[fixture_id])
            system = build_integrated_volterra_operator(
                fx.time, fx.correlation, synthetic=True
            )
            kernels.append(invert_memory_kernel(system).kernel)
            correlations.append(fx.correlation)
        out[fixture_id] = {
            "max_abs_kernel_diff": float(np.max(np.abs(kernels[0] - kernels[1]))),
            "max_abs_correlation_diff": float(
                np.max(np.abs(correlations[0] - correlations[1]))
            ),
        }
    out["max_abs_diff"] = max(
        max(v["max_abs_kernel_diff"], v["max_abs_correlation_diff"])
        for k, v in out.items()
        if isinstance(v, dict)
    )
    return out


def _reconstruction_gate_numbers() -> dict:
    """G-K4/G-K5 maxima over gate-passing fixtures at 5x (Oracle truth)."""
    import numpy as np

    from kernelscope.core.reconstruct import reconstruct_correlation
    from kernelscope.core.spectrum import compute_correlation_spectrum
    from kernelscope.core.types import SpectrumOptions
    from tests.numerical.gate_fixtures import all_gate_specs, oracle_truth_5x, run_gate
    from tests.numerical.oracle_forward import oracle_spectrum

    rows = []
    for spec in all_gate_specs():
        _fx, estimate, decision = run_gate(spec.fixture_id)
        if not decision.allowed:
            continue
        _, truth5 = oracle_truth_5x(spec.fixture_id)
        rec = reconstruct_correlation(estimate, decision, 5)
        extrapolation = rec.time > spec.t_max
        entry = {
            "fixture_id": spec.fixture_id,
            "rmse_full": float(np.sqrt(np.mean((rec.correlation - truth5) ** 2))),
            "rmse_extrapolation": float(
                np.sqrt(
                    np.mean(
                        (rec.correlation[extrapolation] - truth5[extrapolation]) ** 2
                    )
                )
            ),
        }
        for label, window in (("rectangular", None), ("hann", "hann")):
            spectrum = compute_correlation_spectrum(
                rec.time, rec.correlation, SpectrumOptions(window=window)
            )
            true_spectrum = oracle_spectrum(rec.time, truth5, spectrum.omega, window=window)
            mask = true_spectrum > 0.05 * np.max(true_spectrum)
            entry[f"spectrum_error_{label}"] = float(
                np.linalg.norm(spectrum.spectrum[mask] - true_spectrum[mask])
                / np.linalg.norm(true_spectrum[mask])
            )
            entry[f"spectrum_mask_points_{label}"] = int(mask.sum())
            entry["spectrum_n_omega"] = int(spectrum.omega.size)
        rows.append(entry)
    return {
        "n_gate_passing": len(rows),
        "max_rmse_full": max(r["rmse_full"] for r in rows),
        "max_rmse_extrapolation": max(r["rmse_extrapolation"] for r in rows),
        "max_spectrum_error_rectangular": max(
            r["spectrum_error_rectangular"] for r in rows
        ),
        "max_spectrum_error_hann": max(r["spectrum_error_hann"] for r in rows),
        "min_spectrum_mask_points": min(
            min(r["spectrum_mask_points_rectangular"], r["spectrum_mask_points_hann"])
            for r in rows
        ),
        "median_spectrum_mask_points": float(
            np.median(
                [r["spectrum_mask_points_rectangular"] for r in rows]
                + [r["spectrum_mask_points_hann"] for r in rows]
            )
        ),
        "fixtures": rows,
    }


def _peak_rss_mib(resource_module) -> float:
    try:
        for line in pathlib.Path("/proc/self/status").read_text().splitlines():
            if line.startswith("VmHWM:"):
                return int(line.split()[1]) / 1024.0  # kB -> MiB
    except (OSError, ValueError, IndexError):
        pass
    return resource_module.getrusage(resource_module.RUSAGE_SELF).ru_maxrss / 1024.0


def _performance_numbers(runs: int = 25) -> dict:
    """G-K9: 512-point input, 5x prediction, end-to-end pipeline timing.

    One run = validate + Volterra operator + inversion + decay gate +
    5x reconstruction + short/long spectra + analysis report, on the
    512-point KS-C-04 fixture. Peak RSS is this process's ru_maxrss, so
    run via ``--performance`` (isolated subprocess) for the gate number.
    """
    import resource
    import time as time_module

    import numpy as np

    from kernelscope.core.decay import diagnose_kernel
    from kernelscope.core.inversion import invert_memory_kernel
    from kernelscope.core.reconstruct import reconstruct_correlation
    from kernelscope.core.spectrum import compute_correlation_spectrum
    from kernelscope.core.types import SpectrumOptions
    from kernelscope.core.validate import validate_correlation
    from kernelscope.core.volterra import build_integrated_volterra_operator
    from kernelscope.data.synthetic import get_fixture
    from kernelscope.report.build_report import build_analysis_report

    fx = get_fixture("KS-C-04")
    assert fx.time.size == 512, fx.time.size
    data = fx.as_input()

    def pipeline() -> str:
        validation = validate_correlation(data)
        system = build_integrated_volterra_operator(
            data.time, data.correlation, input_sha256=data.input_sha256, synthetic=True
        )
        estimate = invert_memory_kernel(system)
        decision = diagnose_kernel(estimate, validation=validation)
        reconstruction = reconstruct_correlation(estimate, decision, 5)
        spectrum_long = compute_correlation_spectrum(
            reconstruction.time, reconstruction.correlation, SpectrumOptions()
        )
        compute_correlation_spectrum(data.time, data.correlation, SpectrumOptions())
        report = build_analysis_report(
            data, validation, estimate, decision, reconstruction, spectrum_long
        )
        return report.status.value

    pipeline()  # warmup (imports/caches), excluded from timing
    times = []
    status = None
    for _ in range(runs):
        start = time_module.perf_counter()
        status = pipeline()
        times.append(time_module.perf_counter() - start)
    times_sorted = sorted(times)
    p95 = float(np.percentile(times, 95, method="higher"))
    peak_rss_mib = _peak_rss_mib(resource)
    return {
        "fixture_id": "KS-C-04",
        "n_points": 512,
        "horizon_factor": 5,
        "runs": runs,
        "warmup_runs_excluded": 1,
        "status": status,
        "times_seconds": times,
        "median_seconds": float(np.median(times)),
        "p95_seconds": p95,
        "max_seconds": float(max(times)),
        "min_seconds": float(min(times)),
        "sorted_times_seconds": times_sorted,
        "peak_rss_mib": peak_rss_mib,
        "gate_p95_seconds": 2.0,
        "gate_peak_rss_mib": 512.0,
        "pass": bool(p95 < 2.0 and peak_rss_mib < 512.0),
        "method": (
            "perf_counter around validate+operator+inversion+gate+5x "
            "reconstruction+short/long spectra+report; P95 by numpy "
            "percentile(method='higher'); peak RSS = VmHWM of the "
            "isolated --performance subprocess (includes interpreter, "
            "numpy/scipy imports and fixture generation)"
        ),
    }


def run_performance() -> int:
    result = _performance_numbers()
    out = ROOT / "reports" / "T011_performance.json"
    out.write_text(json.dumps(result, indent=2) + "\n")
    print(
        f"performance: runs={result['runs']} median={result['median_seconds'] * 1000:.1f}ms "
        f"P95={result['p95_seconds'] * 1000:.1f}ms max={result['max_seconds'] * 1000:.1f}ms "
        f"peakRSS={result['peak_rss_mib']:.1f}MiB pass={result['pass']}"
    )
    print(f"wrote {out}")
    return 0 if result["pass"] else 1


def _offline_static_checks() -> dict:
    """G-K10 static part: no network code in product, telemetry off, loopback."""
    import re

    pattern = re.compile(
        r"^\s*(import|from)\s+(socket|urllib|requests|http\.client|httpx|aiohttp|"
        r"openai|anthropic|websocket)\b",
        re.MULTILINE,
    )
    hits = []
    for path in sorted((ROOT / "src").rglob("*.py")) + [ROOT / "app.py"]:
        for match in pattern.finditer(path.read_text(encoding="utf-8")):
            hits.append(f"{path.relative_to(ROOT)}: {match.group(0).strip()}")
    config = (ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    return {
        "network_import_hits": hits,
        "gather_usage_stats_false": "gatherUsageStats = false" in config,
        "server_address_loopback": 'address = "127.0.0.1"' in config,
        "server_headless": "headless = true" in config,
    }


def _offline_inner() -> int:
    """Runs inside a network namespace with only loopback (no external route)."""
    import os
    import socket
    import subprocess
    import tempfile
    import time as time_module
    import urllib.request

    result: dict = {}
    # External connectivity must be absent in this namespace.
    try:
        socket.create_connection(("1.1.1.1", 443), timeout=2).close()
        result["external_connect"] = "SUCCEEDED (unexpected)"
    except OSError as exc:
        result["external_connect"] = f"blocked: {type(exc).__name__}"
    # App runs and exports with no network.
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "app.py")).run(timeout=120)
    result["apptest_exception"] = [str(e.value) for e in at.exception]
    result["apptest_tabs"] = [tab.label for tab in at.tabs]
    result["apptest_plotly_charts"] = len(at.get("plotly_chart"))
    result["apptest_downloads"] = [b.label for b in at.download_button]
    from kernelscope.core.decay import diagnose_kernel
    from kernelscope.core.inversion import invert_memory_kernel
    from kernelscope.core.reconstruct import reconstruct_correlation
    from kernelscope.core.spectrum import compute_correlation_spectrum
    from kernelscope.core.validate import validate_correlation
    from kernelscope.core.volterra import build_integrated_volterra_operator
    from kernelscope.data.synthetic import get_fixture
    from kernelscope.report.build_report import build_analysis_report, export_analysis

    fx = get_fixture("KS-A-01")
    data = fx.as_input()
    validation = validate_correlation(data)
    system = build_integrated_volterra_operator(
        fx.time, fx.correlation, input_sha256=data.input_sha256, synthetic=True
    )
    estimate = invert_memory_kernel(system)
    decision = diagnose_kernel(estimate, validation=validation)
    reconstruction = reconstruct_correlation(estimate, decision, 3)
    spectrum = compute_correlation_spectrum(reconstruction.time, reconstruction.correlation)
    report = build_analysis_report(data, validation, estimate, decision, reconstruction, spectrum)
    with tempfile.TemporaryDirectory() as tmp:
        paths = export_analysis(report, estimate, decision, reconstruction, spectrum, tmp)
        result["export_files"] = sorted(
            name for name, path in paths.items() if path is not None and path.exists()
        )
    # Streamlit server binds loopback and serves with no external network.
    env = dict(os.environ)
    proc = subprocess.Popen(
        [
            sys.executable, "-m", "streamlit", "run", str(ROOT / "app.py"),
            "--server.address", "127.0.0.1", "--server.port", "8793",
            "--server.headless", "true",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        env=env,
        cwd=str(ROOT),
    )
    try:
        deadline = time_module.time() + 60
        status = None
        while time_module.time() < deadline:
            if proc.poll() is not None:
                break
            try:
                with urllib.request.urlopen("http://127.0.0.1:8793/healthz", timeout=2) as r:
                    status = r.status
                    break
            except Exception:
                time_module.sleep(0.5)
        result["streamlit_healthz_status"] = status
    finally:
        proc.terminate()
        try:
            proc.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()
    print("OFFLINE_INNER_JSON " + json.dumps(result))
    ok = (
        result["external_connect"].startswith("blocked")
        and not result["apptest_exception"]
        and len(result["apptest_tabs"]) == 5
        and result["streamlit_healthz_status"] == 200
        and len(result["export_files"]) == 4
    )
    return 0 if ok else 1


def _offline_numbers() -> dict:
    """G-K10: static checks + true offline run in a network namespace."""
    import shutil
    import subprocess

    static = _offline_static_checks()
    inner = None
    method = None
    if shutil.which("unshare"):
        command = (
            "ip link set lo up && exec "
            f"{sys.executable} {pathlib.Path(__file__).resolve()} --offline-inner"
        )
        proc = subprocess.run(
            ["unshare", "-rn", "sh", "-c", command],
            capture_output=True,
            text=True,
            timeout=300,
            cwd=str(ROOT),
        )
        method = "unshare -rn network namespace, loopback only, no external route"
        for line in proc.stdout.splitlines():
            if line.startswith("OFFLINE_INNER_JSON "):
                inner = json.loads(line[len("OFFLINE_INNER_JSON "):])
        if inner is None:
            inner = {
                "error": "offline inner produced no result",
                "returncode": proc.returncode,
                "stdout_tail": proc.stdout[-2000:],
                "stderr_tail": proc.stderr[-2000:],
            }
    else:
        method = "unshare unavailable; static checks only (NOT a true offline run)"
        inner = {"error": "unshare not available"}
    passed = (
        not static["network_import_hits"]
        and static["gather_usage_stats_false"]
        and static["server_address_loopback"]
        and inner.get("external_connect", "").startswith("blocked")
        and not inner.get("apptest_exception")
        and len(inner.get("apptest_tabs", [])) == 5
        and inner.get("streamlit_healthz_status") == 200
        and len(inner.get("export_files", [])) == 4
    )
    return {"method": method, "static": static, "inner": inner, "pass": bool(passed)}


def run_offline_check() -> int:
    result = _offline_numbers()
    run_offline_check_from(result)
    out = ROOT / "reports" / "T012_privacy_offline.txt"
    print(out.read_text())
    print(f"wrote {out}")
    return 0 if result["pass"] else 1


def _subprocess_json(args: list[str]) -> dict:
    import subprocess

    proc = subprocess.run(
        [sys.executable, str(pathlib.Path(__file__).resolve()), *args],
        capture_output=True,
        text=True,
        timeout=600,
        cwd=str(ROOT),
    )
    print(proc.stdout)
    if proc.stderr:
        print(proc.stderr, file=sys.stderr)
    return {"returncode": proc.returncode}


def run_full() -> int:
    """Full fixture gate summary G-K1..G-K10 (PLAN T011, BOOK 12).

    Exit code is non-zero if any gate FAILs -- including the known G-K2
    failure, which is reported with its numbers, never masked.
    """
    import platform

    import numpy as np

    rows = _gate_rows()
    clean = lambda r: r["noise_snr_db"] is None  # noqa: E731
    clean_abc = [r for r in rows if clean(r) and r["family"] in ("KS-A", "KS-B", "KS-C")]
    n60 = [r for r in rows if r["noise_snr_db"] == 60.0 and r["family"] in ("KS-A", "KS-B", "KS-C")]
    n40 = [r for r in rows if r["noise_snr_db"] == 40.0 and r["family"] in ("KS-A", "KS-B", "KS-C")]
    rejection = [r for r in rows if r["family"] in ("KS-D", "KS-E", "KS-F")]
    recon = _reconstruction_gate_numbers()
    volterra_diff = _volterra_oracle_max_diff()
    reproducibility = _reproducibility_max_diff()

    # Performance in an isolated subprocess so peak RSS is the pipeline's.
    _subprocess_json(["--performance"])
    performance = json.loads((ROOT / "reports" / "T011_performance.json").read_text())
    offline = _offline_numbers()
    # Keep the T012 evidence file in sync with this measurement.
    run_offline_check_from(offline)

    def gate(status_pass: bool, **numbers) -> dict:
        return {"status": "PASS" if status_pass else "FAIL", **numbers}

    gates = {
        "G-K1": gate(
            max(r["kernel_relative_l2_error"] for r in clean_abc) <= 0.05
            and max(r["condition_number"] for r in clean_abc) <= 1e8,
            criterion="clean KS-A/B/C kernel rel L2 <= 5%, cond <= 1e8",
            n=len(clean_abc),
            max_kernel_error=max(r["kernel_relative_l2_error"] for r in clean_abc),
            mean_kernel_error=float(
                np.mean([r["kernel_relative_l2_error"] for r in clean_abc])
            ),
            max_condition_number=max(r["condition_number"] for r in clean_abc),
            allowed=sum(r["allowed"] for r in clean_abc),
            per_family_max_error={
                fam: max(
                    r["kernel_relative_l2_error"] for r in clean_abc if r["family"] == fam
                )
                for fam in ("KS-A", "KS-B", "KS-C")
            },
        ),
        "G-K2": gate(
            all(r["kernel_relative_l2_error"] <= 0.05 for r in n60),
            criterion="60 dB KS-A/B/C kernel rel L2 <= 5% per fixture",
            n=len(n60),
            max_kernel_error=max(r["kernel_relative_l2_error"] for r in n60),
            mean_kernel_error=float(np.mean([r["kernel_relative_l2_error"] for r in n60])),
            over_gate=[
                {
                    "fixture_id": r["fixture_id"],
                    "kernel_error": r["kernel_relative_l2_error"],
                    "status": r["status"],
                    "sensitivity_diff": r["sensitivity_diff"],
                }
                for r in n60
                if r["kernel_relative_l2_error"] > 0.05
            ],
            allowed=sum(r["allowed"] for r in n60),
            sensitivity_rejected=sum(
                1 for r in n60 if r["status"] == "REJECT_REGULARIZATION_UNSTABLE"
            ),
            note=(
                "FAIL is the measured outcome under SPEC 1.1 / ADR-010 "
                "(robust GCV alpha=1.4 ratified, BOOK 5.5 ||D2 a|| "
                "penalty q=1, knot gap 0.010*t_max; KS-C calibration "
                "approved, KS-F per amended section 11.1): "
                "over-gate fixtures are sensitivity-rejected, not "
                "extrapolated, but the per-fixture 5% error gate itself "
                "is not met. Archived as FAIL (final review R2 "
                "FINAL_VERDICT: FAIL); PASS would need a future "
                "SPEC 2.0 decision."
            ),
        ),
        "G-K3": gate(
            all(
                r["kernel_relative_l2_error"] <= 0.10 or not r["allowed"] for r in n40
            ),
            criterion="40 dB kernel rel L2 <= 10% or rejected",
            n=len(n40),
            max_kernel_error=max(r["kernel_relative_l2_error"] for r in n40),
            allowed=sum(r["allowed"] for r in n40),
            allowed_ids=[r["fixture_id"] for r in n40 if r["allowed"]],
            violations=[
                r["fixture_id"]
                for r in n40
                if r["kernel_relative_l2_error"] > 0.10 and r["allowed"]
            ],
        ),
        "G-K4": gate(
            recon["max_rmse_extrapolation"] <= 0.05 and recon["max_rmse_full"] <= 0.05,
            criterion="gate-passing reconstruction RMSE <= 5% to 5x",
            n_gate_passing=recon["n_gate_passing"],
            max_rmse_full=recon["max_rmse_full"],
            max_rmse_extrapolation=recon["max_rmse_extrapolation"],
        ),
        "G-K5": gate(
            recon["max_spectrum_error_rectangular"] <= 0.05
            and recon["max_spectrum_error_hann"] <= 0.05,
            criterion="spectrum normalized L2 <= 5% (true spectrum > 5% peak)",
            n_gate_passing=recon["n_gate_passing"],
            max_spectrum_error_rectangular=recon["max_spectrum_error_rectangular"],
            max_spectrum_error_hann=recon["max_spectrum_error_hann"],
            min_mask_points=recon["min_spectrum_mask_points"],
            median_mask_points=recon["median_spectrum_mask_points"],
        ),
        "G-K6": gate(
            sum(r["allowed"] for r in rejection) == 0 and len(rejection) >= 20,
            criterion="non-decaying/ill-conditioned false allows = 0 (>=20 fixtures)",
            n_rejection_fixtures=len(rejection),
            false_allows=sum(r["allowed"] for r in rejection),
            clean_KS_F_allowed=sum(
                r["allowed"] for r in rejection if r["family"] == "KS-F" and clean(r)
            ),
            noise_KS_F_allowed=sum(
                r["allowed"]
                for r in rejection
                if r["family"] == "KS-F" and not clean(r)
            ),
        ),
        "G-K7": gate(
            volterra_diff <= 1e-10,
            criterion="Volterra matrix vs independent double-loop Oracle <= 1e-10",
            max_abs_diff=volterra_diff,
        ),
        "G-K8": gate(
            reproducibility["max_abs_diff"] <= 1e-10,
            criterion="same-seed rerun max abs diff <= 1e-10",
            **reproducibility,
        ),
        "G-K9": gate(
            performance["pass"],
            criterion="512-point 5x pipeline P95 < 2s, peak RSS < 512MiB",
            runs=performance["runs"],
            median_seconds=performance["median_seconds"],
            p95_seconds=performance["p95_seconds"],
            max_seconds=performance["max_seconds"],
            peak_rss_mib=performance["peak_rss_mib"],
        ),
        "G-K10": gate(
            offline["pass"],
            criterion="offline start/run/export, 0 humans, no telemetry/API/LLM/GPU",
            method=offline["method"],
            static=offline["static"],
            inner=offline["inner"],
        ),
    }
    summary = {
        "schema": "kernelscope.gate-summary/v1",
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "numpy": np.__version__,
        },
        "n_fixtures": len(rows),
        "allow_rates": {
            "clean_KS_A": _allow(rows, lambda r: clean(r) and r["family"] == "KS-A"),
            "clean_KS_B": _allow(rows, lambda r: clean(r) and r["family"] == "KS-B"),
            "clean_KS_C": _allow(rows, lambda r: clean(r) and r["family"] == "KS-C"),
            "clean_KS_ABC": _allow(clean_abc, lambda r: True),
            "noise60_KS_ABC": _allow(n60, lambda r: True),
            "noise40_KS_ABC": _allow(n40, lambda r: True),
            "rejection_DEF_all": _allow(rejection, lambda r: True),
        },
        "gates": gates,
        "overall": "PASS" if all(g["status"] == "PASS" for g in gates.values()) else "FAIL",
        "fixtures": rows,
        "reconstruction_fixtures": recon["fixtures"],
    }
    out = ROOT / "reports" / "T011_gate_summary.json"
    out.write_text(json.dumps(summary, indent=2) + "\n")
    (ROOT / "reports" / "repro_p064.json").write_text(json.dumps(summary, indent=2) + "\n")
    md = ROOT / "reports" / "T011_gate_summary.md"
    md.write_text(_gate_summary_markdown(summary))
    for name, entry in gates.items():
        print(f"{name}: {entry['status']}  {entry['criterion']}")
    print(f"overall: {summary['overall']} (G-K2 FAIL archived, SPEC 1.1 / ADR-010)")
    print(f"wrote {out}\nwrote {md}")
    return 0 if summary["overall"] == "PASS" else 1


def _allow(rows: list[dict], predicate) -> dict:
    selected = [r for r in rows if predicate(r)]
    return {"allowed": sum(r["allowed"] for r in selected), "n": len(selected)}


def run_offline_check_from(result: dict) -> None:
    """Write reports/T012_privacy_offline.txt from a measured result."""
    out = ROOT / "reports" / "T012_privacy_offline.txt"
    lines = [
        "T012 privacy / offline evidence (G-K10)",
        "=======================================",
        f"Method: {result['method']}",
        "",
        "Static checks (product code src/ + app.py):",
        f"  network/LLM import hits: {result['static']['network_import_hits']}",
        f"  gatherUsageStats = false: {result['static']['gather_usage_stats_false']}",
        f"  server address 127.0.0.1: {result['static']['server_address_loopback']}",
        f"  server headless: {result['static']['server_headless']}",
        "",
        "Offline run (network namespace, loopback only):",
        json.dumps(result["inner"], indent=2),
        "",
        "Data handling: imported CSV/JSON is parsed in local process memory;",
        "exports are browser downloads (default: nothing written to the",
        "project directory); no telemetry, external API, LLM or GPU call;",
        "0 real humans in validation (synthetic fixtures only).",
        "",
        f"G-K10 offline: {'PASS' if result['pass'] else 'FAIL'}",
    ]
    out.write_text("\n".join(lines) + "\n")


def _gate_summary_markdown(summary: dict) -> str:
    gates = summary["gates"]
    lines = [
        "# T011 full gate summary (G-K1..G-K10)",
        "",
        "Regenerate with `python scripts/repro_p064.py` (full data:",
        "`reports/T011_gate_summary.json`; performance detail:",
        "`reports/T011_performance.json`; offline detail:",
        "`reports/T012_privacy_offline.txt`). Exit code is non-zero while",
        "any gate FAILs. G-K2 FAIL below is the measured outcome under",
        "SPEC 1.1 / ADR-010 (robust GCV alpha=1.4 ratified into the spec,",
        "BOOK 5.5 ||D2 a|| penalty q=1 unchanged, q=1.1 not adopted;",
        "KS-C calibration approved, KS-F per amended section 11.1),",
        "reported with numbers, not masked. Archived as FAIL (final",
        "review R2 FINAL_VERDICT: FAIL); PASS would need SPEC 2.0.",
        "",
        "| gate | status | measured |",
        "|---|---|---|",
    ]
    measured = {
        "G-K1": (
            f"max err {gates['G-K1']['max_kernel_error']:.2%}, "
            f"max cond {gates['G-K1']['max_condition_number']:.3g}, "
            f"allowed {gates['G-K1']['allowed']}/{gates['G-K1']['n']}"
        ),
        "G-K2": (
            f"max err {gates['G-K2']['max_kernel_error']:.2%}, "
            f"mean {gates['G-K2']['mean_kernel_error']:.2%}, "
            f"over gate: "
            + ", ".join(
                f"{o['fixture_id']} {o['kernel_error']:.2%} ({o['status']})"
                for o in gates["G-K2"]["over_gate"]
            )
            + f"; allowed {gates['G-K2']['allowed']}/{gates['G-K2']['n']}"
        ),
        "G-K3": (
            f"max err {gates['G-K3']['max_kernel_error']:.2%}, "
            f"allowed {gates['G-K3']['allowed']}/{gates['G-K3']['n']}, "
            f"violations {gates['G-K3']['violations']}"
        ),
        "G-K4": (
            f"max RMSE full {gates['G-K4']['max_rmse_full']:.3%}, "
            f"extrapolation {gates['G-K4']['max_rmse_extrapolation']:.3%} "
            f"({gates['G-K4']['n_gate_passing']} gate-passing)"
        ),
        "G-K5": (
            f"max spectrum err rectangular "
            f"{gates['G-K5']['max_spectrum_error_rectangular']:.3%}, "
            f"Hann {gates['G-K5']['max_spectrum_error_hann']:.3%}, "
            f"mask points min {gates['G-K5']['min_mask_points']}, "
            f"median {gates['G-K5']['median_mask_points']:.0f}"
        ),
        "G-K6": (
            f"false allows {gates['G-K6']['false_allows']}/"
            f"{gates['G-K6']['n_rejection_fixtures']} rejection fixtures"
        ),
        "G-K7": f"max abs diff {gates['G-K7']['max_abs_diff']:.3g}",
        "G-K8": f"max abs diff {gates['G-K8']['max_abs_diff']:.3g}",
        "G-K9": (
            f"P95 {gates['G-K9']['p95_seconds'] * 1000:.1f} ms, "
            f"median {gates['G-K9']['median_seconds'] * 1000:.1f} ms, "
            f"peak RSS {gates['G-K9']['peak_rss_mib']:.1f} MiB "
            f"({gates['G-K9']['runs']} runs, 512 points, 5x)"
        ),
        "G-K10": gates["G-K10"]["method"],
    }
    for name in [f"G-K{i}" for i in range(1, 11)]:
        lines.append(f"| {name} | {gates[name]['status']} | {measured[name]} |")
    lines += ["", "## Allow rates", "", "| set | allowed |", "|---|---:|"]
    for key, entry in summary["allow_rates"].items():
        lines.append(f"| {key} | {entry['allowed']}/{entry['n']} |")
    lines += ["", f"Overall: **{summary['overall']}**", ""]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--oracle-only", action="store_true")
    group.add_argument("--decay-gate", action="store_true")
    group.add_argument("--reconstruction", action="store_true")
    group.add_argument("--performance", action="store_true")
    group.add_argument("--offline-check", action="store_true")
    group.add_argument("--offline-inner", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.decay_gate:
        return run_decay_gate()
    if args.reconstruction:
        return run_reconstruction()
    if args.oracle_only:
        return run_oracle()
    if args.performance:
        return run_performance()
    if args.offline_check:
        return run_offline_check()
    if args.offline_inner:
        return _offline_inner()
    return run_full()


if __name__ == "__main__":
    raise SystemExit(main())
