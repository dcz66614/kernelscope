"""Day-5 numerical gate probe (PLAN 11, BOOK 12).

Reports per-fixture relative L2 kernel error for clean KS-A/B/C (gate
G-K1: <=5%), 60 dB noise (G-K2: <=5%) and 40 dB noise (G-K3: <=10% or
rejection via >10% GCV-neighbourhood sensitivity). Writes
reports/gate_probe.json. Exit code 0 iff G-K1 passes; noisy-gate verdicts
are reported in the JSON/stdout without masking.
"""

from __future__ import annotations

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from kernelscope.core.inversion import invert_memory_kernel, relative_kernel_error  # noqa: E402
from kernelscope.core.volterra import build_integrated_volterra_operator  # noqa: E402
from kernelscope.data.synthetic import generate_fixture, list_fixture_specs  # noqa: E402


def main() -> int:
    rows = []
    for spec in list_fixture_specs():
        if spec.family not in ("KS-A", "KS-B", "KS-C"):
            continue
        fx = generate_fixture(spec)
        system = build_integrated_volterra_operator(fx.time, fx.correlation, synthetic=True)
        est = invert_memory_kernel(system)
        err = relative_kernel_error(est.kernel, fx.kernel_true)
        rows.append(
            {
                "fixture_id": spec.fixture_id,
                "family": spec.family,
                "noise_snr_db": spec.noise_snr_db,
                "relative_l2_error": err,
                "lambda_selected": est.lambda_selected,
                "condition_number": est.condition_number,
                "effective_rank": est.effective_rank,
                "sensitivity_diff": est.sensitivity_diff,
                "residual_rms": est.residual_rms,
            }
        )
        print(
            f"{spec.fixture_id:16s} err={err * 100:7.3f}% lam={est.lambda_selected:.3g} "
            f"cond={est.condition_number:.3g} sens={est.sensitivity_diff * 100:.1f}%"
        )

    clean = [r for r in rows if r["noise_snr_db"] is None]
    n60 = [r for r in rows if r["noise_snr_db"] == 60.0]
    n40 = [r for r in rows if r["noise_snr_db"] == 40.0]
    gates = {
        "G-K1_clean_le_5pct": {
            "pass": all(r["relative_l2_error"] <= 0.05 for r in clean),
            "max_error": max(r["relative_l2_error"] for r in clean),
            "n": len(clean),
        },
        "G-K2_60db_le_5pct": {
            "pass": all(r["relative_l2_error"] <= 0.05 for r in n60),
            "max_error": max(r["relative_l2_error"] for r in n60),
            "mean_error": sum(r["relative_l2_error"] for r in n60) / len(n60),
            "n_over_gate": sum(r["relative_l2_error"] > 0.05 for r in n60),
            "n": len(n60),
        },
        "G-K3_40db_le_10pct_or_reject": {
            "pass": all(
                r["relative_l2_error"] <= 0.10 or r["sensitivity_diff"] > 0.10 for r in n40
            ),
            "max_error": max(r["relative_l2_error"] for r in n40),
            "n": len(n40),
        },
    }
    print(json.dumps(gates, indent=2))
    out = pathlib.Path(__file__).resolve().parents[1] / "reports" / "gate_probe.json"
    out.write_text(json.dumps({"gates": gates, "fixtures": rows}, indent=2) + "\n")
    print(f"wrote {out}")
    return 0 if gates["G-K1_clean_le_5pct"]["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
