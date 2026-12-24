"""Streamlit layout, controls and pipeline wiring (BOOK 6.1, FR01-FR12).

The UI only calls public core/io/report APIs; it contains no scientific
algorithm. Diagnostics (gate status and per-check values) are rendered
outside the plot area and cannot be hidden by legend interaction. A
rejected gate, an unconfirmed assumption, an unconfirmed small
renormalization, or a failed reconstruction all withhold the prediction
curve: ``AnalysisState.reconstruction`` is then ``None`` (or a failed
status record) and the reconstruction tab shows diagnostics only.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass

import numpy as np
import streamlit as st

from kernelscope import ALGORITHM_VERSION, __version__
from kernelscope.core.decay import diagnose_kernel
from kernelscope.core.inversion import invert_memory_kernel
from kernelscope.core.reconstruct import ALLOWED_HORIZON_FACTORS, reconstruct_correlation
from kernelscope.core.spectrum import compute_correlation_spectrum
from kernelscope.core.types import (
    ALLOWED_BASIS_COUNTS,
    DEFAULT_BASIS_COUNT,
    AnalysisReport,
    CorrelationInput,
    DecayDecision,
    InversionOptions,
    KernelEstimate,
    Reconstruction,
    Spectrum,
    SpectrumOptions,
    Status,
    ValidationReport,
)
from kernelscope.core.validate import validate_correlation
from kernelscope.core.volterra import build_integrated_volterra_operator
from kernelscope.data.synthetic import get_fixture, list_fixture_specs
from kernelscope.io.csv_io import read_correlation_csv
from kernelscope.io.json_io import read_correlation_json
from kernelscope.report.build_report import build_analysis_report
from kernelscope.ui import tabs

TAB_LABELS = ("数据检查", "记忆核反演", "衰减判定", "长时重建与频谱", "导出与报告")
SOURCE_PRESET = "合成预设"
SOURCE_IMPORT = "本地导入 CSV/JSON"
TIME_UNITS = ("ps", "ns", "fs", "us", "ms", "s")
# C(0) deviation above this needs explicit renormalization confirmation
# (BOOK 6.2); the validator's hard tolerance is 1e-2 (core.validate).
RENORM_CONFIRM_EPS = 1e-12

_FAMILY_LABELS = {
    "KS-A": "单指数",
    "KS-B": "双指数",
    "KS-C": "阻尼振荡",
    "KS-D": "常数/非衰减（应拒绝）",
    "KS-E": "长记忆（应拒绝）",
    "KS-F": "病态/近抵消（应拒绝）",
}


@dataclass
class AnalysisState:
    """Everything the five tabs render, computed once per interaction."""

    data: CorrelationInput
    source_label: str  # "SYNTHETIC" or "LOCAL_IMPORT"
    validation: ValidationReport
    estimate: KernelEstimate
    decision: DecayDecision
    reconstruction: Reconstruction | None
    spectrum_short: Spectrum
    spectrum_long: Spectrum | None
    report: AnalysisReport
    horizon_factor: int
    spectrum_window: str | None
    c0_original: float
    renormalized: bool = False
    blocked_reason: str | None = None


def preset_options() -> list[str]:
    """All frozen synthetic presets (clean + noise variants), labelled."""
    options = []
    for spec in list_fixture_specs():
        label = f"{spec.fixture_id} · {_FAMILY_LABELS[spec.family]}"
        if spec.noise_snr_db is not None:
            label += f" · {spec.noise_snr_db:g} dB 噪声"
        options.append(label)
    return options


def preset_data(option_label: str, *, assumption_confirmed: bool, time_unit: str):
    fixture_id = option_label.split(" · ")[0]
    data = get_fixture(fixture_id).as_input(assumption_confirmed=assumption_confirmed)
    data.time_unit = time_unit
    return data


def imported_data(
    file_name: str,
    payload: bytes,
    *,
    assumption_confirmed: bool,
    time_unit: str,
) -> CorrelationInput:
    """Parse an uploaded CSV/JSON; imported data is never labelled synthetic."""
    if file_name.lower().endswith(".json"):
        data = read_correlation_json(payload, assumption_confirmed=assumption_confirmed)
    else:
        data = read_correlation_csv(
            payload,
            time_unit=time_unit,
            assumption_confirmed=assumption_confirmed,
            source_name=file_name,
        )
    # BOOK 6.1: a user-imported file is LOCAL_IMPORT even if its metadata
    # claims synthetic provenance; do not carry the synthetic flag/seed.
    data.synthetic = False
    data.seed = None
    data.source_name = file_name
    return data


def run_pipeline(
    data: CorrelationInput,
    *,
    source_label: str,
    n_basis: int = DEFAULT_BASIS_COUNT,
    horizon_factor: int = 3,
    spectrum_window: str | None = None,
    renormalize_confirmed: bool = False,
) -> AnalysisState:
    """Validate -> invert -> gate -> (only if allowed) reconstruct/spectrum."""
    c0_original = float(data.correlation[0]) if data.correlation.size else float("nan")
    renormalized = False
    blocked_reason = None
    if np.isfinite(c0_original) and abs(c0_original - 1.0) > RENORM_CONFIRM_EPS:
        if renormalize_confirmed and c0_original != 0.0:
            data = dataclasses.replace(data, correlation=data.correlation / c0_original)
            renormalized = True
        else:
            blocked_reason = (
                f"C(0)={c0_original:.6g} 与 1 有微小偏差；未确认归一化修正前"
                "不生成预测曲线（原值不被自动改写）。"
            )

    validation = validate_correlation(data)
    system = build_integrated_volterra_operator(
        data.time,
        data.correlation,
        input_sha256=data.input_sha256,
        synthetic=data.synthetic,
    )
    estimate = invert_memory_kernel(system, InversionOptions(n_basis=n_basis))
    decision = diagnose_kernel(estimate, validation=validation)
    if blocked_reason is not None and decision.allowed:
        # Normalization unconfirmed: the C(0)=1 assumption is not
        # established, so neither the decision nor the exported report
        # may carry EXTRAPOLATION_ALLOWED (T013 review P2-4).
        decision = dataclasses.replace(
            decision,
            status=Status.MODEL_ASSUMPTION_UNCONFIRMED,
            allowed=False,
            reasons=decision.reasons + (blocked_reason,),
        )

    reconstruction = None
    spectrum_long = None
    if decision.allowed and blocked_reason is None:
        reconstruction = reconstruct_correlation(estimate, decision, horizon_factor)
        if reconstruction.status is not Status.RECONSTRUCTION_FAILED:
            spectrum_long = compute_correlation_spectrum(
                reconstruction.time,
                reconstruction.correlation,
                SpectrumOptions(window=spectrum_window),
                time_unit=data.time_unit,
                input_sha256=data.input_sha256,
                synthetic=data.synthetic,
            )
    spectrum_short = compute_correlation_spectrum(
        data.time,
        data.correlation,
        SpectrumOptions(window=spectrum_window),
        time_unit=data.time_unit,
        input_sha256=data.input_sha256,
        synthetic=data.synthetic,
    )
    report_spectrum = spectrum_long if spectrum_long is not None else spectrum_short
    report = build_analysis_report(
        data,
        validation,
        estimate,
        decision,
        reconstruction,
        report_spectrum,
        spectrum_source="reconstructed" if spectrum_long is not None else "input",
    )
    return AnalysisState(
        data=data,
        source_label=source_label,
        validation=validation,
        estimate=estimate,
        decision=decision,
        reconstruction=reconstruction,
        spectrum_short=spectrum_short,
        spectrum_long=spectrum_long,
        report=report,
        horizon_factor=horizon_factor,
        spectrum_window=spectrum_window,
        c0_original=c0_original,
        renormalized=renormalized,
        blocked_reason=blocked_reason,
    )


def _sidebar_controls() -> dict:
    st.sidebar.header("控制")
    source = st.sidebar.radio("数据来源", [SOURCE_PRESET, SOURCE_IMPORT], key="source_kind")
    controls: dict = {"source": source}
    if source == SOURCE_PRESET:
        controls["preset"] = st.sidebar.selectbox("预设样本", preset_options(), key="preset")
        controls["upload"] = None
    else:
        controls["preset"] = None
        controls["upload"] = st.sidebar.file_uploader(
            "导入 CSV/JSON（两列 time,C 或 kernelscope.correlation/v1）",
            type=["csv", "json"],
            key="upload",
        )
    controls["time_unit"] = st.sidebar.selectbox("时间单位", TIME_UNITS, key="time_unit")
    controls["assumption_confirmed"] = st.sidebar.checkbox(
        "我确认：实值标量平衡自相关，C(0)=1，Ċ(0)=0",
        value=source == SOURCE_PRESET,
        key=f"assumption_{source}",
    )
    controls["n_basis"] = st.sidebar.selectbox(
        "基函数数量（三次 B-spline）",
        list(ALLOWED_BASIS_COUNTS),
        index=list(ALLOWED_BASIS_COUNTS).index(DEFAULT_BASIS_COUNT),
        key="n_basis",
    )
    controls["regularization"] = st.sidebar.selectbox(
        "正则化模式（规格冻结）",
        [
            "Tikhonov D2 + 稳健 GCV α=1.4（31 点对数 λ 网格 1e-10..1e3，"
            "BOOK §5.5；SPEC 1.1 / ADR-010 转正）"
        ],
        key="regularization",
    )
    controls["horizon_factor"] = st.sidebar.selectbox(
        "预测倍数（最大 5×）",
        list(ALLOWED_HORIZON_FACTORS),
        index=list(ALLOWED_HORIZON_FACTORS).index(3),
        format_func=lambda v: f"{v}×",
        key="horizon_factor",
    )
    st.sidebar.caption(
        "本地离线运行：无遥测、无外部 API/LLM/GPU；导入数据只在本机进程内存处理。"
    )
    return controls


def main() -> None:
    st.set_page_config(page_title="KernelScope 记忆核实验台", layout="wide")
    st.title("KernelScope 记忆核实验台")
    st.caption(
        f"版本 {__version__} · 算法 {ALGORITHM_VERSION} · "
        "合成数据数值演示与诊断，不声称真实体系准确性 · 导出见「导出与报告」Tab"
    )
    controls = _sidebar_controls()

    state: AnalysisState | None = None
    load_error: str | None = None
    try:
        if controls["source"] == SOURCE_PRESET:
            data = preset_data(
                controls["preset"],
                assumption_confirmed=controls["assumption_confirmed"],
                time_unit=controls["time_unit"],
            )
            source_label = "SYNTHETIC"
        elif controls["upload"] is not None:
            data = imported_data(
                controls["upload"].name,
                controls["upload"].getvalue(),
                assumption_confirmed=controls["assumption_confirmed"],
                time_unit=controls["time_unit"],
            )
            source_label = "LOCAL_IMPORT"
        else:
            data = None
            source_label = "LOCAL_IMPORT"
            load_error = "尚未导入文件：请在左侧选择 CSV/JSON 文件（数据不离开本机）。"
        if data is not None:
            state = run_pipeline(
                data,
                source_label=source_label,
                n_basis=int(controls["n_basis"]),
                horizon_factor=int(controls["horizon_factor"]),
                spectrum_window=st.session_state.get("spectrum_window_value"),
                renormalize_confirmed=bool(
                    st.session_state.get(
                        f"renorm_confirm_{data.input_sha256[:12]}", False
                    )
                ),
            )
    except ValueError as exc:
        load_error = f"输入被拒绝（不做静默修正）：{exc}"

    if state is not None:
        name = state.data.source_name or "未命名输入"
        banner = f"数据来源：{state.source_label} · {name} · 状态：{state.decision.status.value}"
        if state.decision.allowed and state.blocked_reason is None:
            st.success(banner + "（全部冻结门控通过，允许外推）")
        else:
            st.error(banner + "（拒绝外推：不生成预测曲线，诊断见下方 Tab）")
        if state.blocked_reason is not None:
            st.warning(state.blocked_reason)
    elif load_error is not None:
        st.error(load_error)

    tab_objects = st.tabs(list(TAB_LABELS))
    renderers = (
        tabs.render_data_tab,
        tabs.render_kernel_tab,
        tabs.render_decay_tab,
        tabs.render_reconstruction_tab,
        tabs.render_export_tab,
    )
    for tab_object, renderer in zip(tab_objects, renderers, strict=True):
        with tab_object:
            if state is None:
                st.error(load_error or "无有效数据。")
            else:
                renderer(state)
