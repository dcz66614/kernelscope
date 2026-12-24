"""CSV import/export (BOOK 6.6, 8, 13.1; FR02/FR10).

Correlation CSV is exactly two columns: time and C. A header row is
optional; recognized headers contain "time" for the first column and
"c"/"corr" for the second (e.g. ``time_ps,C``). Import never silently
fixes data: NaN/Inf, duplicate or non-uniform time, illegal length
(outside 64..4096) and non-normalized C(0) are rejected with the
validation issues listed. An unconfirmed model assumption does not
block import; it blocks extrapolation at the gate.

Floats are written with ``%.17g`` so CSV round-trips are exact.
"""

from __future__ import annotations

import csv
import io
import pathlib

import numpy as np
import pandas as pd

from kernelscope.core.types import CorrelationInput, Reconstruction, Spectrum, Status
from kernelscope.core.validate import validate_correlation


def _read_text(source: str | pathlib.Path | bytes) -> tuple[str, str | None]:
    if isinstance(source, bytes):
        return source.decode("utf-8"), None
    path = pathlib.Path(source)
    return path.read_text(encoding="utf-8"), path.name


def _check_importable(data: CorrelationInput) -> CorrelationInput:
    report = validate_correlation(data)
    if report.status is Status.INPUT_INVALID:
        raise ValueError("invalid correlation input: " + "; ".join(report.issues))
    return data


def read_correlation_csv(
    source: str | pathlib.Path | bytes,
    *,
    time_unit: str = "ps",
    synthetic: bool = False,
    seed: int | None = None,
    assumption_confirmed: bool = False,
    source_name: str | None = None,
    observable: str | None = None,
) -> CorrelationInput:
    """Read a two-column time/C CSV; reject anything validate rejects."""
    text, file_name = _read_text(source)
    try:
        frame = pd.read_csv(io.StringIO(text), header=None, dtype=str)
    except Exception as exc:  # pandas parser errors -> uniform ValueError
        raise ValueError(f"could not parse CSV: {exc}") from exc
    if frame.shape[1] != 2:
        raise ValueError(f"correlation CSV must have exactly 2 columns, got {frame.shape[1]}")
    rows = frame.values.tolist()
    if rows:
        try:
            [float(rows[0][0]), float(rows[0][1])]
        except (TypeError, ValueError):
            header = [str(cell).strip().lower() for cell in rows[0]]
            if "time" not in header[0] or not ("corr" in header[1] or header[1] == "c"):
                raise ValueError(
                    f"unrecognized CSV header {rows[0]!r}; expected e.g. 'time_ps,C'"
                ) from None
            rows = rows[1:]
    try:
        values = np.array([[float(a), float(b)] for a, b in rows], dtype=np.float64)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"correlation CSV contains non-numeric values: {exc}") from exc
    if values.size == 0:
        raise ValueError("correlation CSV contains no data rows")
    data = CorrelationInput(
        time=values[:, 0],
        correlation=values[:, 1],
        time_unit=time_unit,
        synthetic=synthetic,
        seed=seed,
        source_name=source_name or file_name,
        assumption_confirmed=assumption_confirmed,
        observable=observable,
    )
    return _check_importable(data)


def _write_table(path: str | pathlib.Path, header: list[str], columns: list) -> pathlib.Path:
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        for row in zip(*columns, strict=True):
            writer.writerow([format(v, ".17g") if isinstance(v, float) else v for v in row])
    return path


def write_correlation_csv(data: CorrelationInput, path: str | pathlib.Path) -> pathlib.Path:
    return _write_table(
        path,
        [f"time_{data.time_unit}", "C"],
        [data.time.tolist(), data.correlation.tolist()],
    )


def write_kernel_csv(
    path: str | pathlib.Path,
    time: np.ndarray,
    kernel: np.ndarray,
    *,
    kernel_truncated: np.ndarray | None = None,
    time_unit: str = "ps",
) -> pathlib.Path:
    columns: list = [
        np.asarray(time, dtype=np.float64).tolist(),
        np.asarray(kernel, dtype=np.float64).tolist(),
    ]
    header = [f"time_{time_unit}", "kernel"]
    if kernel_truncated is not None:
        header.append("kernel_truncated")
        columns.append(np.asarray(kernel_truncated, dtype=np.float64).tolist())
    return _write_table(path, header, columns)


def write_reconstruction_csv(
    path: str | pathlib.Path, reconstruction: Reconstruction, *, time_unit: str = "ps"
) -> pathlib.Path:
    """Time, C and region flag; only for successful reconstructions."""
    if reconstruction.status is Status.RECONSTRUCTION_FAILED:
        raise ValueError("a failed reconstruction has no prediction curve to export")
    observed_until = reconstruction.observed_until
    regions = [
        "observed" if observed_until is not None and t <= observed_until else "prediction"
        for t in reconstruction.time
    ]
    return _write_table(
        path,
        [f"time_{time_unit}", "correlation", "region"],
        [reconstruction.time.tolist(), reconstruction.correlation.tolist(), regions],
    )


def write_spectrum_csv(
    path: str | pathlib.Path, spectrum: Spectrum, *, time_unit: str = "ps"
) -> pathlib.Path:
    return _write_table(
        path,
        [f"omega_rad_per_{time_unit}", "spectrum"],
        [spectrum.omega.tolist(), spectrum.spectrum.tolist()],
    )
