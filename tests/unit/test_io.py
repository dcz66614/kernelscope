"""CSV/JSON import-export round-trips and rejections (T009, FR02/FR10)."""

import json

import numpy as np
import pytest

from kernelscope.core.types import INPUT_SCHEMA, CorrelationInput
from kernelscope.data.synthetic import get_fixture
from kernelscope.io.csv_io import read_correlation_csv, write_correlation_csv
from kernelscope.io.json_io import (
    correlation_from_dict,
    correlation_to_dict,
    read_correlation_json,
    write_correlation_json,
)


def sample_input() -> CorrelationInput:
    return get_fixture("KS-A-01").as_input()


def csv_text(time, correlation, header="time_ps,C") -> bytes:
    lines = [header] if header else []
    lines += [f"{t:.17g},{c:.17g}" for t, c in zip(time, correlation, strict=True)]
    return ("\n".join(lines) + "\n").encode()


def test_csv_roundtrip_exact(tmp_path):
    data = sample_input()
    path = write_correlation_csv(data, tmp_path / "in.csv")
    back = read_correlation_csv(
        path, time_unit="ps", synthetic=True, seed=data.seed, assumption_confirmed=True
    )
    assert np.array_equal(back.time, data.time)
    assert np.array_equal(back.correlation, data.correlation)
    assert back.input_sha256 == data.input_sha256
    assert back.synthetic and back.seed == data.seed
    assert back.source_name == "in.csv"


@pytest.mark.parametrize("header", ["time_ps,C", "time,correlation", "Time,C", None])
def test_csv_header_variants(header):
    data = sample_input()
    back = read_correlation_csv(csv_text(data.time, data.correlation, header))
    assert np.allclose(back.correlation, data.correlation)


def test_csv_rejects_bad_header():
    data = sample_input()
    with pytest.raises(ValueError, match="header"):
        read_correlation_csv(csv_text(data.time, data.correlation, "x,y"))


def test_csv_rejects_three_columns():
    with pytest.raises(ValueError, match="2 columns"):
        read_correlation_csv(b"time_ps,C,extra\n0,1,2\n")


def mutated(**changes):
    data = sample_input()
    time, correlation = data.time.copy(), data.correlation.copy()
    for key, value in changes.items():
        if key == "time":
            time = value
        else:
            correlation = value
    return time, correlation


def test_csv_rejects_nan():
    time, correlation = mutated()
    correlation[10] = np.nan
    with pytest.raises(ValueError, match="NaN"):
        read_correlation_csv(csv_text(time, correlation))


def test_csv_rejects_duplicate_time():
    time, correlation = mutated()
    time[10] = time[9]
    with pytest.raises(ValueError, match="strictly increasing"):
        read_correlation_csv(csv_text(time, correlation))


def test_csv_rejects_nonuniform_grid():
    time, correlation = mutated()
    time[100:] += 0.01
    with pytest.raises(ValueError, match="not uniform"):
        read_correlation_csv(csv_text(time, correlation))


@pytest.mark.parametrize("n", [63, 4097])
def test_csv_rejects_illegal_length(n):
    time = np.linspace(0.0, 2.0, n)
    correlation = np.exp(-time)
    correlation[0] = 1.0
    with pytest.raises(ValueError, match="outside"):
        read_correlation_csv(csv_text(time, correlation))


def test_csv_rejects_unnormalized():
    time, correlation = mutated()
    correlation = correlation * 0.5
    with pytest.raises(ValueError, match="not normalized"):
        read_correlation_csv(csv_text(time, correlation))


def test_json_roundtrip_preserves_metadata(tmp_path):
    data = sample_input()
    path = write_correlation_json(data, tmp_path / "in.json")
    back = read_correlation_json(path, assumption_confirmed=True)
    assert np.array_equal(back.time, data.time)
    assert np.array_equal(back.correlation, data.correlation)
    assert back.input_sha256 == data.input_sha256
    assert back.synthetic is True
    assert back.seed == data.seed
    assert back.time_unit == "ps"
    assert back.source_name == "KS-A-01"
    assert back.observable == "synthetic_scalar"
    assert back.correlation_kind == "equilibrium_autocorrelation"


def test_json_schema_shape():
    obj = correlation_to_dict(sample_input())
    assert obj["schema"] == INPUT_SCHEMA == "kernelscope.correlation/v1"
    assert obj["metadata"]["normalization"] == "C0=1"
    assert len(obj["time"]) == len(obj["correlation"]) == 401


def test_json_rejects_wrong_schema():
    obj = correlation_to_dict(sample_input())
    obj["schema"] = "kernelscope.correlation/v2"
    with pytest.raises(ValueError, match="schema"):
        correlation_from_dict(obj)


def test_json_rejects_nan_and_mismatch_and_duplicate():
    obj = correlation_to_dict(sample_input())
    obj["correlation"][5] = float("nan")
    with pytest.raises(ValueError, match="NaN"):
        correlation_from_dict(obj)

    obj = correlation_to_dict(sample_input())
    obj["correlation"] = obj["correlation"][:-1]
    with pytest.raises(ValueError, match="length mismatch"):
        correlation_from_dict(obj)

    obj = correlation_to_dict(sample_input())
    obj["time"][10] = obj["time"][9]
    with pytest.raises(ValueError, match="strictly increasing"):
        correlation_from_dict(obj)


def test_json_rejects_wrong_kind_and_normalization():
    obj = correlation_to_dict(sample_input())
    obj["metadata"]["correlation_kind"] = "cross_correlation"
    with pytest.raises(ValueError, match="correlation_kind"):
        correlation_from_dict(obj)

    obj = correlation_to_dict(sample_input())
    obj["metadata"]["normalization"] = "C0=2"
    with pytest.raises(ValueError, match="normalization"):
        correlation_from_dict(obj)


def test_json_bytes_and_dict_sources():
    data = sample_input()
    raw = json.dumps(correlation_to_dict(data)).encode()
    assert read_correlation_json(raw).seed == data.seed
    assert read_correlation_json(correlation_to_dict(data)).seed == data.seed
