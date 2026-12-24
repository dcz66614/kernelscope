"""Five Streamlit tabs (BOOK 6.2-6.6).

Diagnostics are plain text/tables outside the Plotly figures, so hiding
a legend trace can never hide a gate conclusion. The reconstruction tab
draws a prediction curve only when the gate allowed extrapolation and
reconstruction succeeded; otherwise it shows the rejection status and
reasons and no prediction figure at all.
"""

from __future__ import annotations

import json
import pathlib
import tempfile

import numpy as np
import streamlit as st

from kernelscope.core.types import Status
from kernelscope.report.build_report import export_analysis
from kernelscope.ui import plots

_CHECK_LABELS = {
    "tail_rms": "尾部 20% RMS ≤ 最大包络 5%",
    "decay_deadline": "持续低于 5% 起点 ≤ 80% 观测窗",
    "tail_slope": "末段包络对数斜率 < 0",
    "sensitivity": "GCV 邻域核差异 ≤ 10%",
    "condition": "条件数 ≤ 1e8",
    "input_residual": "输入验证 + 残差健全性",
}


def _source_caption(state) -> None:
    name = state.data.source_name or "未命名输入"
    st.caption(f"数据来源：{state.source_label} · {name} · 状态：{state.decision.status.value}")


def _fmt(value: float | None, spec: str = ".4g") -> str:
    return "n/a" if value is None else format(value, spec)


def render_data_tab(state) -> None:
    _source_caption(state)
    data, validation = state.data, state.validation
    st.plotly_chart(plots.correlation_figure(data), width="stretch")
    finite_ok = bool(np.all(np.isfinite(data.time)) and np.all(np.isfinite(data.correlation)))
    cols = st.columns(4)
    cols[0].metric("点数", validation.n_points)
    cols[1].metric(f"Δt ({data.time_unit})", _fmt(validation.dt))
    cols[2].metric(f"总观测时间 ({data.time_unit})", _fmt(validation.t_max))
    cols[3].metric("C(0)", _fmt(validation.c0, ".6g"))
    st.write(f"有限值检查：{'PASS' if finite_ok else 'FAIL'}")
    normalized_ok = validation.c0 is not None and abs(validation.c0 - 1.0) <= 1e-2
    st.write(f"归一化检查（|C(0)-1| ≤ 0.01）：{'PASS' if normalized_ok else 'FAIL'}")
    st.write(f"输入验证状态：{validation.status.value}")
    for issue in validation.issues:
        st.warning(issue)
    if abs(state.c0_original - 1.0) > 1e-12:
        st.write(
            f"C(0) 原值 {state.c0_original:.6g}；归一化修正值 1.0"
            f"（全部 C 除以 {state.c0_original:.6g}）。源文件不被改写。"
        )
        st.checkbox(
            "我明确确认上述微小归一化修正",
            value=state.renormalized,
            key=f"renorm_confirm_{state.data.input_sha256[:12]}",
        )
        if state.renormalized:
            st.info("已按确认应用归一化修正（仅内存副本）。")


def render_kernel_tab(state) -> None:
    _source_caption(state)
    estimate = state.estimate
    log_y = st.checkbox("对数纵轴（振荡/负核默认线性轴）", value=False, key="kernel_log_y")
    st.plotly_chart(
        plots.kernel_figure(estimate, time_unit=state.data.time_unit, log_y=log_y),
        width="stretch",
    )
    st.plotly_chart(plots.gcv_figure(estimate), width="stretch")
    cols = st.columns(3)
    cols[0].metric("条件数（列归一化）", _fmt(estimate.condition_number, ".4g"))
    cols[1].metric("有效秩", estimate.effective_rank)
    cols[2].metric("残差 RMS", _fmt(estimate.residual_rms, ".4g"))
    cols = st.columns(3)
    cols[0].metric("基系数数量", estimate.n_basis)
    cols[1].metric("选定 λ", _fmt(estimate.lambda_selected, ".4g"))
    cols[2].metric("求解耗时 (s)", _fmt(estimate.solve_seconds, ".3g"))
    st.write(
        f"正则化敏感性（1.05× GCV 邻域最大核差异）：{estimate.sensitivity_diff:.2%}"
        "（冻结上限 10%；图中的带是 1.05× GCV 邻域的逐点 min/max 包络，不是置信区间）"
    )
    st.write(f"反演状态：{estimate.status.value}；门控状态：{state.decision.status.value}")


def render_decay_tab(state) -> None:
    _source_caption(state)
    decision = state.decision
    if decision.allowed:
        st.success(f"主状态：{decision.status.value}（允许外推）")
    else:
        st.error(f"主状态：{decision.status.value}（拒绝外推，不显示预测结果图）")
    figure = plots.envelope_figure(
        decision, float(state.data.time[-1]), time_unit=state.data.time_unit
    )
    if figure is not None:
        st.plotly_chart(figure, width="stretch")
    rows = []
    for key, passed in decision.checks.items():
        value = decision.check_values.get(key)
        threshold = decision.thresholds.get(key)
        if key in ("tail_rms", "sensitivity"):
            value_text = "n/a" if value is None else f"{value:.2%}"
            threshold_text = f"{threshold:.0%}"
        else:
            value_text = _fmt(value)
            threshold_text = _fmt(threshold)
        rows.append(
            {
                "门控条件": _CHECK_LABELS.get(key, key),
                "结论": "PASS" if passed else "FAIL",
                "实际数值": value_text,
                "冻结阈值": threshold_text,
            }
        )
    st.dataframe(rows, hide_index=True, width="stretch")
    cols = st.columns(3)
    cols[0].metric("尾部 RMS 比", _fmt(decision.tail_ratio, ".2%"))
    cols[1].metric(f"持续低于 5% 起点 ({state.data.time_unit})", _fmt(decision.decay_time))
    cols[2].metric("末段包络对数斜率", _fmt(decision.tail_slope))
    for reason in decision.reasons:
        st.write(f"- {reason}")


def render_reconstruction_tab(state) -> None:
    _source_caption(state)
    st.selectbox(
        "频谱窗口函数",
        [None, "hann"],
        format_func=lambda v: "无窗口（矩形）" if v is None else "Hann（一侧余弦渐变）",
        key="spectrum_window_value",
    )
    reconstruction = state.reconstruction
    figure = plots.reconstruction_figure(state.data, reconstruction)
    if figure is None:
        if reconstruction is not None and reconstruction.status is Status.RECONSTRUCTION_FAILED:
            st.error("重建状态：RECONSTRUCTION_FAILED（数值发散，未生成预测曲线）")
        elif state.blocked_reason is not None:
            st.error(f"未生成预测曲线：{state.blocked_reason}")
        else:
            st.error(
                f"未生成预测曲线：门控状态 {state.decision.status.value}，"
                "拒绝时只显示诊断与可导出证据。"
            )
            for reason in state.decision.reasons:
                st.write(f"- {reason}")
    else:
        st.plotly_chart(figure, width="stretch")
        cols = st.columns(3)
        cols[0].metric("预测倍数", f"{reconstruction.horizon_factor:g}×")
        cols[1].metric("重建末端幅值 |C|", _fmt(reconstruction.end_amplitude))
        cols[2].metric("重建状态", reconstruction.status.value)
        st.write(
            f"有限支持核 T_K={_fmt(reconstruction.kernel_support_time)} {state.data.time_unit}，"
            f"余弦渐变起点 {_fmt(reconstruction.taper_start_time)} {state.data.time_unit}；"
            "超过 5× 不允许。"
        )
    st.plotly_chart(
        plots.spectrum_figure(state.spectrum_short, state.spectrum_long),
        width="stretch",
    )
    spectrum = state.spectrum_long or state.spectrum_short
    st.write(
        "correlation-derived spectrum（单边余弦变换）：状态 FINITE_HORIZON，"
        f"频率单位 {spectrum.frequency_unit}，频率间隔 Δω={_fmt(spectrum.delta_omega)}，"
        f"积分时长 T={_fmt(spectrum.horizon)} {state.data.time_unit}，"
        f"窗口 {spectrum.window or 'none'} {spectrum.window_params}。"
        "有限时长谱不冒充已收敛谱，不含量子修正/仪器展宽，"
        "不标注为 IR/Raman/VSFG 谱。"
    )
    if state.spectrum_long is None:
        st.info("仅显示输入短窗谱；拒绝外推时无重建长窗谱。")


def _export_payloads(state) -> dict[str, bytes]:
    """Audited export files as download payloads (nothing persisted)."""
    spectrum = state.spectrum_long or state.spectrum_short
    with tempfile.TemporaryDirectory() as tmp:
        paths = export_analysis(
            state.report,
            state.estimate,
            state.decision,
            state.reconstruction,
            spectrum,
            tmp,
            time_unit=state.data.time_unit,
        )
        payloads: dict[str, bytes] = {}
        for name, path in paths.items():
            if path is None:
                continue
            if name == "analysis.json":
                record = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
                record["exports"] = {
                    key: (pathlib.Path(value).name if value else None)
                    for key, value in record["exports"].items()
                }
                payloads[name] = (json.dumps(record, indent=2) + "\n").encode()
            else:
                payloads[name] = pathlib.Path(path).read_bytes()
    return payloads


def render_export_tab(state) -> None:
    _source_caption(state)
    st.write(
        "下载审计报告与数据表。拒绝外推时不提供 correlation_reconstructed.csv；"
        "默认不自动写入项目目录。PNG 图像可用各图右上角工具栏的下载按钮导出。"
        "不生成论文式结论，不调用 LLM。"
    )
    payloads = _export_payloads(state)
    mime = {
        "analysis.json": "application/json",
        "kernel.csv": "text/csv",
        "correlation_reconstructed.csv": "text/csv",
        "spectrum.csv": "text/csv",
    }
    for name in ("analysis.json", "kernel.csv", "correlation_reconstructed.csv", "spectrum.csv"):
        if name in payloads:
            st.download_button(
                f"下载 {name}",
                data=payloads[name],
                file_name=name,
                mime=mime[name],
                key=f"download_{name}",
            )
        else:
            st.write(f"{name}：未生成（门控未通过或重建失败，无预测曲线可导出）")
    st.write(f"输入 SHA-256：{state.data.input_sha256}")
    st.write(f"算法版本：{state.report.algorithm_version}；状态：{state.report.status.value}")
    with st.expander("analysis.json 预览"):
        # Preview exactly the downloadable payload (exports basenames),
        # not report.to_dict() whose exports may carry temp-dir paths.
        st.json(json.loads(payloads["analysis.json"].decode()))
