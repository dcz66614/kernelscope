"""End-to-end pipeline: import -> invert -> gate -> reconstruct -> export.

Allowed path produces all four export files with round-trippable
analysis.json; rejected path produces no prediction file and removes a
stale one (T009 contract, exercised end to end for T011).
"""

from __future__ import annotations

import json

from kernelscope.core.decay import diagnose_kernel
from kernelscope.core.inversion import invert_memory_kernel
from kernelscope.core.reconstruct import reconstruct_correlation
from kernelscope.core.spectrum import compute_correlation_spectrum
from kernelscope.core.types import Status
from kernelscope.core.validate import validate_correlation
from kernelscope.core.volterra import build_integrated_volterra_operator
from kernelscope.data.synthetic import get_fixture
from kernelscope.io.csv_io import read_correlation_csv, write_correlation_csv
from kernelscope.io.json_io import read_analysis_json
from kernelscope.report.build_report import build_analysis_report, export_analysis


def pipeline(data, factor=5):
    validation = validate_correlation(data)
    system = build_integrated_volterra_operator(
        data.time, data.correlation, input_sha256=data.input_sha256, synthetic=data.synthetic
    )
    estimate = invert_memory_kernel(system)
    decision = diagnose_kernel(estimate, validation=validation)
    reconstruction = None
    if decision.allowed:
        reconstruction = reconstruct_correlation(estimate, decision, factor)
        spectrum = compute_correlation_spectrum(reconstruction.time, reconstruction.correlation)
        source = "reconstructed"
    else:
        spectrum = compute_correlation_spectrum(data.time, data.correlation)
        source = "input"
    report = build_analysis_report(
        data, validation, estimate, decision, reconstruction, spectrum, spectrum_source=source
    )
    return estimate, decision, reconstruction, spectrum, report


def test_allowed_end_to_end_from_csv_import(tmp_path):
    fx = get_fixture("KS-C-01")
    csv_path = write_correlation_csv(fx.as_input(), tmp_path / "input.csv")
    data = read_correlation_csv(csv_path, time_unit="ps", assumption_confirmed=True)
    assert data.synthetic is False  # imported file is not labelled synthetic
    estimate, decision, reconstruction, spectrum, report = pipeline(data)
    assert decision.status is Status.EXTRAPOLATION_ALLOWED
    assert reconstruction.time[-1] == 5 * fx.spec.t_max
    paths = export_analysis(report, estimate, decision, reconstruction, spectrum, tmp_path / "out")
    assert all(path is not None and path.exists() for path in paths.values())
    loaded = read_analysis_json(paths["analysis.json"])
    assert loaded["status"] == "EXTRAPOLATION_ALLOWED"
    assert loaded["synthetic"] is False
    assert loaded["reconstruction"]["horizon_factor"] == 5
    kernel_lines = paths["kernel.csv"].read_text().strip().splitlines()
    assert len(kernel_lines) == fx.time.size + 1
    recon_lines = paths["correlation_reconstructed.csv"].read_text().strip().splitlines()
    assert recon_lines[0].endswith("region")
    assert any(line.endswith("prediction") for line in recon_lines)


def test_rejected_end_to_end_exports_no_prediction(tmp_path):
    fx = get_fixture("KS-F-01")
    data = fx.as_input()
    estimate, decision, reconstruction, spectrum, report = pipeline(data)
    assert decision.status is Status.REJECT_KERNEL_NOT_DECAYED
    assert reconstruction is None
    assert report.reconstruction is None
    out = tmp_path / "out"
    out.mkdir()
    stale = out / "correlation_reconstructed.csv"
    stale.write_text("stale prediction from an earlier run\n")
    paths = export_analysis(report, estimate, decision, reconstruction, spectrum, out)
    assert paths["correlation_reconstructed.csv"] is None
    assert not stale.exists()
    loaded = json.loads(paths["analysis.json"].read_text())
    assert loaded["status"] == "REJECT_KERNEL_NOT_DECAYED"
    assert loaded["reconstruction"] is None
    assert loaded["decision"]["checks"]["tail_rms"] is False
