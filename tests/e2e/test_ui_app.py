"""Streamlit UI smoke tests (T010, BOOK 6, FR12).

Playwright is dev-only tooling (not in the pinned runtime environment);
the five FR12 browser screenshots are delivered in screenshots/ (see
screenshots/README.md). Streamlit AppTest exercises the real app script:
five tabs, preset allow/reject paths, assumption gate, CSV import, and
the rule that a rejected gate produces no prediction chart/download.
"""

from __future__ import annotations

import pathlib

import pytest
from streamlit.testing.v1 import AppTest

from kernelscope.data.synthetic import get_fixture
from kernelscope.ui import plots
from kernelscope.ui.layout import TAB_LABELS, preset_data, run_pipeline

APP = str(pathlib.Path(__file__).resolve().parents[2] / "app.py")
TIMEOUT = 120


def run_app() -> AppTest:
    at = AppTest.from_file(APP).run(timeout=TIMEOUT)
    assert not at.exception, at.exception
    return at


def select_preset(at: AppTest, fixture_id: str) -> AppTest:
    selectbox = next(s for s in at.selectbox if s.label == "预设样本")
    option = next(o for o in selectbox.options if o.startswith(fixture_id + " "))
    selectbox.set_value(option).run(timeout=TIMEOUT)
    assert not at.exception, at.exception
    return at


def all_text(at: AppTest) -> str:
    parts = [element.value for element in at.markdown]
    parts += [element.value for element in at.caption]
    parts += [element.value for element in at.success]
    parts += [element.value for element in at.error]
    parts += [element.value for element in at.warning]
    parts += [element.value for element in at.info]
    return "\n".join(str(p) for p in parts)


def test_five_tabs_and_allowed_preset():
    at = run_app()
    assert [tab.label for tab in at.tabs] == list(TAB_LABELS)
    text = all_text(at)
    assert "SYNTHETIC" in text
    assert "EXTRAPOLATION_ALLOWED" in text
    # C(t), K(t), GCV, envelope, reconstruction, spectrum.
    assert len(at.get("plotly_chart")) == 6
    downloads = [button.label for button in at.download_button]
    assert downloads == [
        "下载 analysis.json",
        "下载 kernel.csv",
        "下载 correlation_reconstructed.csv",
        "下载 spectrum.csv",
    ]


@pytest.mark.parametrize("fixture_id", ["KS-F-01", "KS-D-01", "KS-E-01"])
def test_rejected_preset_has_no_prediction(fixture_id):
    at = select_preset(run_app(), fixture_id)
    text = all_text(at)
    assert "REJECT_KERNEL_NOT_DECAYED" in text
    assert "未生成预测曲线" in text
    # No reconstruction chart (5 charts, not 6) and no prediction download.
    assert len(at.get("plotly_chart")) == 5
    downloads = [button.label for button in at.download_button]
    assert "下载 correlation_reconstructed.csv" not in downloads
    assert "correlation_reconstructed.csv：未生成" in text
    # Diagnostics remain visible as text/table outside the figures.
    assert len(at.dataframe) >= 1
    assert "tail_rms" in text or "尾部 20% RMS" in str(at.dataframe[0].value)


def test_oscillatory_preset_allowed():
    at = select_preset(run_app(), "KS-C-01")
    assert "EXTRAPOLATION_ALLOWED" in all_text(at)
    assert len(at.get("plotly_chart")) == 6


def test_unconfirmed_assumption_blocks_extrapolation():
    at = run_app()
    checkbox = next(c for c in at.checkbox if c.label.startswith("我确认"))
    checkbox.set_value(False).run(timeout=TIMEOUT)
    assert not at.exception
    assert "MODEL_ASSUMPTION_UNCONFIRMED" in all_text(at)
    assert len(at.get("plotly_chart")) == 5


def test_controls_basis_and_horizon():
    at = run_app()
    basis = next(s for s in at.selectbox if s.label.startswith("基函数数量"))
    basis.set_value(32).run(timeout=TIMEOUT)
    assert not at.exception
    horizon = next(s for s in at.selectbox if s.label.startswith("预测倍数"))
    horizon.set_value(5).run(timeout=TIMEOUT)
    assert not at.exception
    assert "EXTRAPOLATION_ALLOWED" in all_text(at)
    assert len(at.get("plotly_chart")) == 6


def _csv_bytes(fixture_id: str, scale_c0: float = 1.0) -> bytes:
    fx = get_fixture(fixture_id)
    lines = ["time_ps,C"]
    lines += [
        f"{t:.17g},{c * scale_c0:.17g}"
        for t, c in zip(fx.time, fx.correlation, strict=True)
    ]
    return ("\n".join(lines) + "\n").encode()


def test_csv_import_local_label_and_assumption_gate():
    at = run_app()
    at.radio[0].set_value("本地导入 CSV/JSON").run(timeout=TIMEOUT)
    assert "尚未导入文件" in all_text(at)
    at.file_uploader[0].set_value(("mydata.csv", _csv_bytes("KS-A-01"), "text/csv"))
    at.run(timeout=TIMEOUT)
    assert not at.exception
    text = all_text(at)
    assert "LOCAL_IMPORT" in text
    assert "MODEL_ASSUMPTION_UNCONFIRMED" in text  # import default: unconfirmed
    assert len(at.get("plotly_chart")) == 5
    checkbox = next(c for c in at.checkbox if c.label.startswith("我确认"))
    checkbox.set_value(True).run(timeout=TIMEOUT)
    assert not at.exception
    assert "EXTRAPOLATION_ALLOWED" in all_text(at)
    assert len(at.get("plotly_chart")) == 6


def test_invalid_import_shows_explicit_error():
    at = run_app()
    at.radio[0].set_value("本地导入 CSV/JSON").run(timeout=TIMEOUT)
    at.file_uploader[0].set_value(("bad.csv", b"time_ps,C\n0,1\n0.1,nan\n", "text/csv"))
    at.run(timeout=TIMEOUT)
    assert not at.exception
    assert "输入被拒绝" in all_text(at)
    assert [tab.label for tab in at.tabs] == list(TAB_LABELS)


def test_reconstruction_figure_none_when_rejected():
    data = preset_data("KS-F-01 · 病态/近抵消（应拒绝）", assumption_confirmed=True, time_unit="ps")
    state = run_pipeline(data, source_label="SYNTHETIC")
    assert state.reconstruction is None
    assert plots.reconstruction_figure(state.data, state.reconstruction) is None
    assert state.spectrum_long is None
    assert state.report.reconstruction is None


def test_reconstruction_figure_traces_when_allowed():
    data = preset_data("KS-A-01 · 单指数", assumption_confirmed=True, time_unit="ps")
    state = run_pipeline(data, source_label="SYNTHETIC", horizon_factor=5)
    figure = plots.reconstruction_figure(state.data, state.reconstruction)
    assert figure is not None
    names = [trace.name for trace in figure.data]
    assert "C_pred (prediction)" in names
    assert "C_input (observed)" in names
    spectrum = plots.spectrum_figure(state.spectrum_short, state.spectrum_long)
    assert {trace.name for trace in spectrum.data} == {
        "S_short (FINITE_HORIZON)",
        "S_long reconstructed (FINITE_HORIZON)",
    }
