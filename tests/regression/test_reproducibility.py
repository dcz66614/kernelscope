"""Reproducibility, operator-oracle and offline-static regression (T011).

Full measured gate numbers live in reports/T011_gate_summary.json
(regenerate: python scripts/repro_p064.py); these tests pin the
identities behind G-K7/G-K8/G-K10 and the summary's internal
consistency, including that a FAIL gate is recorded as FAIL.
"""

from __future__ import annotations

import json
import pathlib
import re

import numpy as np

from kernelscope.core.inversion import invert_memory_kernel
from kernelscope.core.volterra import build_integrated_volterra_operator
from kernelscope.data.synthetic import generate_fixture, list_fixture_specs

ROOT = pathlib.Path(__file__).resolve().parents[2]


def test_same_seed_rerun_max_diff_within_gate():
    spec = next(s for s in list_fixture_specs() if s.fixture_id == "KS-C-01-n60")
    kernels = []
    for _ in range(2):
        fx = generate_fixture(spec)  # fresh generation, not the cache
        system = build_integrated_volterra_operator(fx.time, fx.correlation, synthetic=True)
        kernels.append(invert_memory_kernel(system).kernel)
    assert np.max(np.abs(kernels[0] - kernels[1])) <= 1e-10


def test_volterra_matrix_matches_double_loop_oracle():
    n, dt = 65, 0.005
    rng = np.random.Generator(np.random.PCG64(7))
    t = np.arange(n) * dt
    c = np.exp(-t) + 0.01 * rng.normal(size=n)
    c[0] = 1.0
    h = np.zeros(n)
    for i in range(n):
        total = 0.0
        for m in range(i + 1):
            w = 0.5 if m in (0, i) else 1.0
            if i == 0:
                w = 0.0
            total += w * c[m]
        h[i] = dt * total
    a = np.zeros((n, n))
    for i in range(n):
        for j in range(n):
            if j < i:
                a[i, j] = dt * (0.5 if j == 0 else 1.0) * h[i - j]
    system = build_integrated_volterra_operator(t, c)
    assert np.max(np.abs(system.convolution - a)) <= 1e-10
    assert np.max(np.abs(system.integrated - h)) <= 1e-10


def test_product_code_has_no_network_or_llm_imports():
    pattern = re.compile(
        r"^\s*(import|from)\s+(socket|urllib|requests|http\.client|httpx|aiohttp|"
        r"openai|anthropic|websocket)\b",
        re.MULTILINE,
    )
    hits = []
    for path in sorted((ROOT / "src").rglob("*.py")) + [ROOT / "app.py"]:
        if pattern.search(path.read_text(encoding="utf-8")):
            hits.append(str(path.relative_to(ROOT)))
    assert hits == []
    config = (ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    assert "gatherUsageStats = false" in config
    assert 'address = "127.0.0.1"' in config


def test_gate_summary_report_is_consistent_and_unmasked():
    summary = json.loads((ROOT / "reports" / "T011_gate_summary.json").read_text())
    gates = summary["gates"]
    assert [f"G-K{i}" for i in range(1, 11)] == list(gates)
    assert summary["n_fixtures"] == 108
    # G-K2 status must match its measured numbers, whichever way they fall.
    gk2 = gates["G-K2"]
    assert (gk2["status"] == "PASS") == (gk2["max_kernel_error"] <= 0.05)
    assert (gk2["status"] == "PASS") == (gk2["over_gate"] == [])
    assert gates["G-K6"]["false_allows"] == 0
    assert gates["G-K6"]["n_rejection_fixtures"] >= 20
    assert summary["overall"] == (
        "PASS" if all(g["status"] == "PASS" for g in gates.values()) else "FAIL"
    )
    performance = json.loads((ROOT / "reports" / "T011_performance.json").read_text())
    assert performance["runs"] >= 20
    assert performance["n_points"] == 512
    assert performance["horizon_factor"] == 5
    assert (performance["p95_seconds"] < 2.0) == (gates["G-K9"]["p95_seconds"] < 2.0)
