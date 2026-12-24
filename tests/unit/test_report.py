"""Analysis report assembly/export (T009, BOOK 6.6/13.2, FR10).

Key contract: a rejected gate produces a report with no prediction
curve and no correlation_reconstructed.csv (stale files removed);
state/unit/seed/hash/algorithm_version/synthetic round-trip through
analysis.json.
"""

import csv

import numpy as np
import pytest

from kernelscope import ALGORITHM_VERSION
from kernelscope.core.reconstruct import reconstruct_correlation
from kernelscope.core.spectrum import compute_correlation_spectrum
from kernelscope.core.types import Reconstruction, SpectrumOptions, Status
from kernelscope.core.validate import validate_correlation
from kernelscope.io.json_io import read_analysis_json
from kernelscope.report.build_report import build_analysis_report, export_analysis
from tests.numerical.gate_fixtures import run_gate


def pipeline(fixture_id, factor=3, window=None):
    fx, estimate, decision = run_gate(fixture_id)
    data = fx.as_input()
    validation = validate_correlation(data)
    reconstruction = None
    if decision.allowed:
        reconstruction = reconstruct_correlation(estimate, decision, factor)
        spectrum = compute_correlation_spectrum(
            reconstruction.time,
            reconstruction.correlation,
            SpectrumOptions(window=window),
            time_unit=data.time_unit,
            input_sha256=data.input_sha256,
            synthetic=True,
        )
    else:
        spectrum = compute_correlation_spectrum(
            data.time,
            data.correlation,
            SpectrumOptions(window=window),
            time_unit=data.time_unit,
            input_sha256=data.input_sha256,
            synthetic=True,
        )
    report = build_analysis_report(data, validation, estimate, decision, reconstruction, spectrum)
    return data, estimate, decision, reconstruction, spectrum, report


def test_allowed_report_and_export_roundtrip(tmp_path):
    data, estimate, decision, reconstruction, spectrum, report = pipeline("KS-A-01")
    assert report.status is Status.EXTRAPOLATION_ALLOWED
    assert report.input_sha256 == data.input_sha256
    assert report.synthetic is True
    assert report.algorithm_version == ALGORITHM_VERSION
    assert report.input_summary["seed"] == data.seed
    assert report.input_summary["time_unit"] == "ps"
    assert report.reconstruction["horizon_factor"] == 3
    assert report.spectrum["status"] == "FINITE_HORIZON"
    assert report.spectrum["frequency_unit"] == "rad/ps"
    assert report.spectrum["source"] == "reconstructed"
    assert all(report.decision["checks"].values())

    paths = export_analysis(
        report, estimate, decision, reconstruction, spectrum, tmp_path, time_unit="ps"
    )
    for name in ("analysis.json", "kernel.csv", "correlation_reconstructed.csv", "spectrum.csv"):
        assert paths[name] is not None and paths[name].exists(), name

    loaded = read_analysis_json(paths["analysis.json"])
    assert loaded["schema"] == "kernelscope.analysis/v1"
    assert loaded["status"] == "EXTRAPOLATION_ALLOWED"
    assert loaded["input_sha256"] == data.input_sha256
    assert loaded["algorithm_version"] == ALGORITHM_VERSION
    assert loaded["synthetic"] is True
    assert loaded["input"]["seed"] == data.seed
    assert loaded["exports"]["correlation_reconstructed.csv"].endswith(
        "correlation_reconstructed.csv"
    )

    with paths["kernel.csv"].open() as handle:
        rows = list(csv.reader(handle))
    assert rows[0] == ["time_ps", "kernel", "kernel_truncated"]
    assert len(rows) == 402
    assert float(rows[1][1]) == pytest.approx(estimate.kernel[0], rel=1e-15)

    with paths["correlation_reconstructed.csv"].open() as handle:
        rows = list(csv.reader(handle))
    assert rows[0] == ["time_ps", "correlation", "region"]
    regions = [r[2] for r in rows[1:]]
    assert regions[0] == "observed" and regions[-1] == "prediction"
    assert len(rows) - 1 == reconstruction.time.size

    with paths["spectrum.csv"].open() as handle:
        rows = list(csv.reader(handle))
    assert rows[0] == ["omega_rad_per_ps", "spectrum"]
    assert len(rows) - 1 == spectrum.omega.size


def test_hann_window_recorded_in_report():
    *_, report = pipeline("KS-B-01", window="hann")
    assert report.spectrum["window"] == "hann"
    assert report.spectrum["window_params"]["type"] == "hann"


def test_rejected_report_has_no_prediction_curve(tmp_path):
    data, estimate, decision, reconstruction, spectrum, report = pipeline("KS-D-01")
    assert report.status is Status.REJECT_KERNEL_NOT_DECAYED
    assert report.reconstruction is None
    assert report.spectrum["source"] == "input"
    assert not all(report.decision["checks"].values())
    assert report.decision["check_values"]["tail_rms"] > 0.5

    stale = tmp_path / "correlation_reconstructed.csv"
    stale.write_text("time_ps,correlation,region\n0,1,prediction\n")
    paths = export_analysis(
        report, estimate, decision, reconstruction, spectrum, tmp_path, time_unit="ps"
    )
    assert paths["correlation_reconstructed.csv"] is None
    assert not stale.exists()  # stale prediction removed, never presented
    loaded = read_analysis_json(paths["analysis.json"])
    assert loaded["reconstruction"] is None
    assert loaded["exports"]["correlation_reconstructed.csv"] is None
    assert loaded["status"] == "REJECT_KERNEL_NOT_DECAYED"
    # Kernel + input spectrum evidence is still exported.
    assert paths["kernel.csv"].exists() and paths["spectrum.csv"].exists()


def test_failed_reconstruction_report_status_only(tmp_path):
    data, estimate, decision, _, spectrum, _ = pipeline("KS-A-01")
    failed = Reconstruction(
        time=np.array([0.0, 0.005]),
        correlation=np.array([1.0, 0.99]),
        horizon_factor=5,
        status=Status.RECONSTRUCTION_FAILED,
    )
    validation = validate_correlation(data)
    report = build_analysis_report(data, validation, estimate, decision, failed, spectrum)
    assert report.status is Status.RECONSTRUCTION_FAILED
    assert report.reconstruction == {
        "status": "RECONSTRUCTION_FAILED",
        "horizon_factor": 5,
    }
    paths = export_analysis(report, estimate, decision, failed, spectrum, tmp_path, time_unit="ps")
    assert paths["correlation_reconstructed.csv"] is None
    assert not (tmp_path / "correlation_reconstructed.csv").exists()
