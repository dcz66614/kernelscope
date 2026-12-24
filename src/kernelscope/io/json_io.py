"""JSON import/export (BOOK 8.1, 13.2; FR02/FR10).

Correlation JSON schema ``kernelscope.correlation/v1`` with metadata
(name, observable, time_unit, correlation_kind, normalization,
synthetic, seed) and time/correlation arrays. Analysis JSON schema
``kernelscope.analysis/v1`` is written from ``AnalysisReport.to_dict``.
Import rejects wrong schema, NaN/Inf, duplicate or non-uniform time,
illegal length and non-normalized C(0) via the shared validator.
"""

from __future__ import annotations

import json
import pathlib

import numpy as np

from kernelscope.core.types import (
    ANALYSIS_SCHEMA,
    INPUT_SCHEMA,
    AnalysisReport,
    CorrelationInput,
    Status,
)
from kernelscope.core.validate import validate_correlation


def correlation_to_dict(data: CorrelationInput) -> dict:
    return {
        "schema": INPUT_SCHEMA,
        "metadata": {
            "name": data.source_name,
            "observable": data.observable,
            "time_unit": data.time_unit,
            "correlation_kind": data.correlation_kind,
            "normalization": "C0=1",
            "synthetic": data.synthetic,
            "seed": data.seed,
        },
        "time": [float(v) for v in data.time],
        "correlation": [float(v) for v in data.correlation],
    }


def correlation_from_dict(obj: dict, *, assumption_confirmed: bool = False) -> CorrelationInput:
    """Strict schema-v1 import: metadata types are validated, not coerced.

    Non-dict payloads/metadata, a string ``synthetic`` (bool("false") is
    True), a non-integer seed, or missing time_unit/correlation_kind
    declarations are errors -- physical assumptions are never defaulted
    silently (T013 review P2-6).
    """
    if not isinstance(obj, dict):
        raise ValueError(
            f"expected a JSON object with schema {INPUT_SCHEMA!r}, "
            f"got {type(obj).__name__}"
        )
    if obj.get("schema") != INPUT_SCHEMA:
        raise ValueError(f"expected schema {INPUT_SCHEMA!r}, got {obj.get('schema')!r}")
    metadata = obj.get("metadata")
    if not isinstance(metadata, dict):
        raise ValueError("metadata must be a JSON object declaring time_unit "
                         "and correlation_kind")
    normalization = metadata.get("normalization", "C0=1")
    if normalization != "C0=1":
        raise ValueError(f"normalization={normalization!r} unsupported; expected 'C0=1'")
    for key in ("time_unit", "correlation_kind"):
        if not isinstance(metadata.get(key), str) or not metadata[key]:
            raise ValueError(f"metadata.{key} must be declared as a non-empty string")
    synthetic = metadata.get("synthetic", False)
    if not isinstance(synthetic, bool):
        raise ValueError(f"metadata.synthetic must be a boolean, got {synthetic!r}")
    seed = metadata.get("seed")
    if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int)):
        raise ValueError(f"metadata.seed must be an integer or null, got {seed!r}")
    for key in ("name", "observable"):
        if metadata.get(key) is not None and not isinstance(metadata[key], str):
            raise ValueError(f"metadata.{key} must be a string or null")
    try:
        time = np.array(obj["time"], dtype=np.float64)
        correlation = np.array(obj["correlation"], dtype=np.float64)
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"missing or non-numeric time/correlation arrays: {exc}") from exc
    data = CorrelationInput(
        time=time,
        correlation=correlation,
        time_unit=metadata["time_unit"],
        correlation_kind=metadata["correlation_kind"],
        normalized=True,
        synthetic=synthetic,
        seed=seed,
        source_name=metadata.get("name"),
        assumption_confirmed=assumption_confirmed,
        observable=metadata.get("observable"),
    )
    report = validate_correlation(data)
    if report.status is Status.INPUT_INVALID:
        raise ValueError("invalid correlation input: " + "; ".join(report.issues))
    return data


def read_correlation_json(
    source: str | pathlib.Path | bytes | dict, *, assumption_confirmed: bool = False
) -> CorrelationInput:
    if isinstance(source, dict):
        obj = source
    elif isinstance(source, bytes):
        obj = json.loads(source.decode("utf-8"))
    else:
        obj = json.loads(pathlib.Path(source).read_text(encoding="utf-8"))
    return correlation_from_dict(obj, assumption_confirmed=assumption_confirmed)


def write_correlation_json(data: CorrelationInput, path: str | pathlib.Path) -> pathlib.Path:
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(correlation_to_dict(data), indent=2) + "\n", encoding="utf-8")
    return path


def write_analysis_json(report: AnalysisReport, path: str | pathlib.Path) -> pathlib.Path:
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report.to_dict(), indent=2) + "\n", encoding="utf-8")
    return path


def read_analysis_json(source: str | pathlib.Path | bytes) -> dict:
    if isinstance(source, bytes):
        obj = json.loads(source.decode("utf-8"))
    else:
        obj = json.loads(pathlib.Path(source).read_text(encoding="utf-8"))
    if not isinstance(obj, dict):
        raise ValueError(
            f"expected a JSON object with schema {ANALYSIS_SCHEMA!r}, "
            f"got {type(obj).__name__}"
        )
    if obj.get("schema") != ANALYSIS_SCHEMA:
        raise ValueError(f"expected schema {ANALYSIS_SCHEMA!r}, got {obj.get('schema')!r}")
    return obj
