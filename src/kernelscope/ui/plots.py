"""Plotly figures for the KernelScope UI (BOOK 6.2-6.5, FR12).

Presentation only: every number plotted comes from the core dataclasses;
no equation is re-implemented here. The kernel sensitivity band is the
pointwise min/max envelope of the 1.05x-GCV-neighbourhood kernels
(BOOK 6.3) -- a regularization-stability envelope, not a confidence
interval, and labelled as such. A rejected or failed
reconstruction yields ``None`` from :func:`reconstruction_figure`, so no
prediction curve can be drawn for it.
"""

from __future__ import annotations

import numpy as np
import plotly.graph_objects as go

from kernelscope.core.types import (
    CorrelationInput,
    DecayDecision,
    KernelEstimate,
    Reconstruction,
    Spectrum,
    Status,
)

_HEIGHT = 380


def _layout(fig: go.Figure, title: str, x_title: str, y_title: str) -> go.Figure:
    fig.update_layout(
        title=title,
        xaxis_title=x_title,
        yaxis_title=y_title,
        height=_HEIGHT,
        margin={"l": 60, "r": 20, "t": 50, "b": 50},
        legend={"orientation": "h", "y": -0.18},
    )
    return fig


def correlation_figure(data: CorrelationInput) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=data.time,
            y=data.correlation,
            mode="lines",
            name="C_input",
        )
    )
    fig.add_hline(y=0.0, line_dash="dot", line_color="gray")
    return _layout(
        fig,
        "输入相关函数 C(t)",
        f"t ({data.time_unit})",
        "C(t)",
    )


def kernel_figure(estimate: KernelEstimate, *, time_unit: str = "ps", log_y: bool = False):
    """Kernel estimate with GCV-neighbourhood envelope band and zero line."""
    kernel = np.asarray(estimate.kernel, dtype=np.float64)
    low = estimate.sensitivity_kernel_low
    high = estimate.sensitivity_kernel_high
    if low is None or high is None or np.shape(low) != kernel.shape:
        # Fabricated/legacy estimate without neighbourhood kernels:
        # constant-width scale, explicitly named as such (not an envelope).
        scale = float(estimate.sensitivity_diff * np.sqrt(np.mean(kernel**2)))
        low, high = kernel - scale, kernel + scale
        band_name = "constant sensitivity scale (±sens·RMS(K), not a CI)"
    else:
        band_name = "GCV-neighbourhood kernel envelope (min/max, not a CI)"
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=estimate.time,
            y=np.asarray(high, dtype=np.float64),
            mode="lines",
            line={"width": 0},
            showlegend=False,
            hoverinfo="skip",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=estimate.time,
            y=np.asarray(low, dtype=np.float64),
            mode="lines",
            line={"width": 0},
            fill="tonexty",
            name=band_name,
            hoverinfo="skip",
        )
    )
    fig.add_trace(
        go.Scatter(x=estimate.time, y=kernel, mode="lines", name="K_est")
    )
    fig.add_hline(y=0.0, line_dash="dot", line_color="gray")
    _layout(fig, "记忆核估计 K(t)", f"t ({time_unit})", f"K(t) (1/{time_unit}^2)")
    if log_y:
        fig.update_yaxes(type="log")
    return fig


def gcv_figure(estimate: KernelEstimate) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=estimate.lambda_grid,
            y=estimate.gcv_values,
            mode="lines+markers",
            name="robust GCV α=1.4",
        )
    )
    if np.isfinite(estimate.lambda_selected):
        gcv_min = float(np.min(estimate.gcv_values))
        fig.add_trace(
            go.Scatter(
                x=[estimate.lambda_selected],
                y=[gcv_min],
                mode="markers",
                marker={"size": 12, "symbol": "star"},
                name=f"selected λ={estimate.lambda_selected:.3g}",
            )
        )
        fig.add_hline(
            y=1.05 * gcv_min,
            line_dash="dash",
            line_color="gray",
            annotation_text="1.05× GCV neighbourhood",
        )
    _layout(fig, "稳健 GCV α=1.4 曲线与选定 λ（SPEC 1.1 / ADR-010）", "λ", "robust GCV α=1.4")
    fig.update_xaxes(type="log")
    fig.update_yaxes(type="log")
    return fig


def envelope_figure(decision: DecayDecision, t_max: float, *, time_unit: str = "ps"):
    """Rolling RMS envelope, 5% threshold, decay start and 80% deadline."""
    if decision.envelope is None or decision.max_envelope is None:
        return None
    time = np.linspace(0.0, t_max, decision.envelope.size)
    threshold = 0.05 * decision.max_envelope
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(x=time, y=decision.envelope, mode="lines", name="rolling RMS envelope")
    )
    fig.add_hline(
        y=threshold,
        line_dash="dash",
        line_color="red",
        annotation_text="5% of max envelope",
    )
    fig.add_vline(
        x=0.8 * t_max,
        line_dash="dot",
        line_color="gray",
        annotation_text="80% deadline",
    )
    if decision.decay_time is not None:
        fig.add_vline(
            x=decision.decay_time,
            line_dash="dash",
            line_color="green",
            annotation_text=f"sustained below 5% from t={decision.decay_time:.3g}",
        )
    fig.add_vrect(
        x0=0.8 * t_max,
        x1=t_max,
        fillcolor="gray",
        opacity=0.08,
        line_width=0,
        annotation_text="tail 20%",
    )
    return _layout(fig, "衰减包络与冻结门控阈值", f"t ({time_unit})", f"envelope (1/{time_unit}^2)")


def reconstruction_figure(data: CorrelationInput, reconstruction: Reconstruction | None):
    """Observed vs predicted C(t); ``None`` when no prediction may be shown."""
    if reconstruction is None or reconstruction.status is Status.RECONSTRUCTION_FAILED:
        return None
    observed_until = reconstruction.observed_until or float(data.time[-1])
    observed = reconstruction.time <= observed_until
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(x=data.time, y=data.correlation, mode="lines", name="C_input (observed)")
    )
    fig.add_trace(
        go.Scatter(
            x=reconstruction.time[observed],
            y=reconstruction.correlation[observed],
            mode="lines",
            line={"dash": "solid"},
            name="C_pred (observed region)",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=reconstruction.time[~observed],
            y=reconstruction.correlation[~observed],
            mode="lines",
            line={"dash": "dash"},
            name="C_pred (prediction)",
        )
    )
    fig.add_vline(
        x=observed_until,
        line_dash="dot",
        line_color="gray",
        annotation_text="observation end",
    )
    fig.add_hline(y=0.0, line_dash="dot", line_color="gray")
    return _layout(
        fig,
        f"长时重建 C(t)（{reconstruction.horizon_factor:g}× 观测窗）",
        f"t ({data.time_unit})",
        "C(t)",
    )


def spectrum_figure(short: Spectrum, long: Spectrum | None = None) -> go.Figure:
    """Short-window and (when allowed) reconstructed long-window spectra."""
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=short.omega,
            y=short.spectrum,
            mode="lines",
            name="S_short (FINITE_HORIZON)",
        )
    )
    if long is not None:
        fig.add_trace(
            go.Scatter(
                x=long.omega,
                y=long.spectrum,
                mode="lines",
                line={"dash": "dash"},
                name="S_long reconstructed (FINITE_HORIZON)",
            )
        )
    return _layout(
        fig,
        "correlation-derived spectrum（有限时长，非收敛谱）",
        f"ω ({short.frequency_unit})",
        f"S(ω) ({short.time_unit})",
    )
