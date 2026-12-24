"""Auditable analysis report assembly and export (BOOK 6.6, 8, 13.2; FR10).

``build_analysis_report`` packs input summary, kernel diagnostics, the
decay-gate decision (every check with its measured value and frozen
threshold), reconstruction summary and spectrum summary into an
``AnalysisReport`` carrying status, algorithm version, input SHA-256 and
the synthetic flag. A rejected gate (or a failed reconstruction) never
puts a prediction curve into the report: ``reconstruction`` is then
``None`` (rejected) or a status-only record (failed), and
``export_analysis`` writes no ``correlation_reconstructed.csv`` --
removing a stale one from the export directory if present, so an old
prediction can never be mistaken for a current result.
"""

from __future__ import annotations

import pathlib

import numpy as np

from kernelscope.core.types import (
    AnalysisReport,
    CorrelationInput,
    DecayDecision,
    KernelEstimate,
    Reconstruction,
    Spectrum,
    Status,
    ValidationReport,
)
from kernelscope.io.csv_io import (
    write_kernel_csv,
    write_reconstruction_csv,
    write_spectrum_csv,
)
from kernelscope.io.json_io import write_analysis_json


def _float_or_none(value: float | None) -> float | None:
    return float(value) if value is not None and np.isfinite(value) else None


def build_analysis_report(
    data: CorrelationInput,
    validation: ValidationReport,
    estimate: KernelEstimate,
    decision: DecayDecision,
    reconstruction: Reconstruction | None = None,
    spectrum: Spectrum | None = None,
    *,
    spectrum_source: str | None = None,
) -> AnalysisReport:
    # A rejected gate status is never masked by a (spurious) failed
    # reconstruction record; RECONSTRUCTION_FAILED only tops the report
    # when the gate allowed extrapolation and reconstruction then failed
    # (T013 review P2-9).
    if (
        decision.allowed
        and reconstruction is not None
        and reconstruction.status is Status.RECONSTRUCTION_FAILED
    ):
        status = Status.RECONSTRUCTION_FAILED
    else:
        status = decision.status

    input_summary = {
        "name": data.source_name,
        "observable": data.observable,
        "n_points": int(data.time.size),
        "dt": _float_or_none(validation.dt),
        "t_max": _float_or_none(validation.t_max),
        "time_unit": data.time_unit,
        "correlation_kind": data.correlation_kind,
        "normalization": "C0=1",
        "c0": _float_or_none(validation.c0),
        "synthetic": data.synthetic,
        "seed": data.seed,
        "assumption_confirmed": data.assumption_confirmed,
        "validation_status": validation.status.value,
        "validation_issues": list(validation.issues),
        "input_sha256": data.input_sha256,
    }
    kernel = {
        "n_basis": estimate.n_basis,
        "lambda_selected": _float_or_none(estimate.lambda_selected),
        "gcv_min": _float_or_none(float(np.min(estimate.gcv_values))),
        "condition_number": _float_or_none(estimate.condition_number),
        "effective_rank": estimate.effective_rank,
        "residual_rms": _float_or_none(estimate.residual_rms),
        "sensitivity_diff": _float_or_none(estimate.sensitivity_diff),
        "sensitivity_lambdas": [float(v) for v in estimate.sensitivity_lambdas],
        "tail_ratio": _float_or_none(decision.tail_ratio),
        "decay_time": _float_or_none(decision.decay_time),
        "tail_slope": _float_or_none(decision.tail_slope),
        "envelope_window": decision.envelope_window,
        "max_envelope": _float_or_none(decision.max_envelope),
        "solve_seconds": estimate.solve_seconds,
        "time_unit": data.time_unit,
    }
    decision_dict = {
        "status": decision.status.value,
        "allowed": decision.allowed,
        "checks": dict(decision.checks),
        "check_values": {k: _float_or_none(v) for k, v in decision.check_values.items()},
        "thresholds": dict(decision.thresholds),
        "reasons": list(decision.reasons),
    }

    reconstruction_dict: dict | None = None
    if reconstruction is not None and decision.allowed:
        if reconstruction.status is Status.RECONSTRUCTION_FAILED:
            reconstruction_dict = {
                "status": Status.RECONSTRUCTION_FAILED.value,
                "horizon_factor": reconstruction.horizon_factor,
            }
        else:
            reconstruction_dict = {
                "status": reconstruction.status.value,
                "horizon_factor": reconstruction.horizon_factor,
                "dt": _float_or_none(reconstruction.dt),
                "observed_until": _float_or_none(reconstruction.observed_until),
                "kernel_support_time": _float_or_none(reconstruction.kernel_support_time),
                "taper_start_time": _float_or_none(reconstruction.taper_start_time),
                "end_amplitude": _float_or_none(reconstruction.end_amplitude),
                "n_points": int(reconstruction.time.size),
                "t_end": float(reconstruction.time[-1]),
                "time_unit": data.time_unit,
            }

    spectrum_dict: dict | None = None
    if spectrum is not None:
        spectrum_dict = {
            "kind": "correlation-derived-cosine-transform",
            "status": spectrum.status.value,
            "source": spectrum_source or ("reconstructed" if reconstruction_dict else "input"),
            "frequency_unit": spectrum.frequency_unit,
            "window": spectrum.window,
            "window_params": dict(spectrum.window_params),
            "delta_omega": _float_or_none(spectrum.delta_omega),
            "horizon": _float_or_none(spectrum.horizon),
            "n_omega": int(spectrum.omega.size),
            "omega_max": float(spectrum.omega[-1]) if spectrum.omega.size else None,
        }

    return AnalysisReport(
        status=status,
        input_summary=input_summary,
        kernel=kernel,
        decision=decision_dict,
        reconstruction=reconstruction_dict,
        spectrum=spectrum_dict,
        input_sha256=data.input_sha256,
        synthetic=data.synthetic,
    )


def export_analysis(
    report: AnalysisReport,
    estimate: KernelEstimate,
    decision: DecayDecision,
    reconstruction: Reconstruction | None,
    spectrum: Spectrum | None,
    out_dir: str | pathlib.Path,
    *,
    time_unit: str = "ps",
) -> dict[str, pathlib.Path | None]:
    """Write analysis.json + kernel.csv (+ spectrum/reconstruction CSVs).

    The reconstruction CSV is written only for a gate-passing, successful
    reconstruction; otherwise any stale file of that name in ``out_dir``
    is removed and the export record is ``None``.
    """
    out_dir = pathlib.Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths: dict[str, pathlib.Path | None] = {
        "analysis.json": out_dir / "analysis.json",
        "kernel.csv": out_dir / "kernel.csv",
        "correlation_reconstructed.csv": None,
        "spectrum.csv": None,
    }
    truncated = reconstruction.kernel_truncated if reconstruction is not None else None
    write_kernel_csv(
        paths["kernel.csv"],
        estimate.time,
        estimate.kernel,
        kernel_truncated=truncated if decision.allowed else None,
        time_unit=time_unit,
    )
    if spectrum is not None:
        paths["spectrum.csv"] = write_spectrum_csv(
            out_dir / "spectrum.csv", spectrum, time_unit=time_unit
        )
    reconstruction_path = out_dir / "correlation_reconstructed.csv"
    if (
        decision.allowed
        and reconstruction is not None
        and reconstruction.status is not Status.RECONSTRUCTION_FAILED
    ):
        paths["correlation_reconstructed.csv"] = write_reconstruction_csv(
            reconstruction_path, reconstruction, time_unit=time_unit
        )
    elif reconstruction_path.exists():
        reconstruction_path.unlink()
    report.exported_files = {
        name: (str(path) if path is not None else None) for name, path in paths.items()
    }
    write_analysis_json(report, paths["analysis.json"])
    return paths
