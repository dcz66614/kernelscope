"""Independent explicit double-loop Oracle for the Volterra operator (FR04)."""

import numpy as np
import pytest

from kernelscope.core.basis import (
    bspline_basis,
    evaluate_kernel,
    make_knots,
    second_difference_matrix,
)
from kernelscope.core.volterra import build_integrated_volterra_operator, design_matrix


def oracle_system(t, c):
    """Hand-written loops straight from BOOK 5.4; shares no production code."""
    n = len(t)
    dt = t[1] - t[0]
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
                w = 0.5 if j == 0 else 1.0
                a[i, j] = dt * w * h[i - j]
    return h, a


@pytest.mark.parametrize("n,dt", [(8, 0.1), (33, 0.02), (65, 0.005)])
def test_operator_matches_double_loop_oracle(n, dt):
    rng = np.random.Generator(np.random.PCG64(7))
    t = np.arange(n) * dt
    c = np.exp(-t) + 0.01 * rng.normal(size=n)
    c[0] = 1.0
    system = build_integrated_volterra_operator(t, c)
    h_oracle, a_oracle = oracle_system(t, c)
    assert np.max(np.abs(system.integrated - h_oracle)) <= 1e-10
    assert np.max(np.abs(system.convolution - a_oracle)) <= 1e-10
    assert np.max(np.abs(system.rhs - (1.0 - c))) <= 1e-10


def test_endpoint_conventions():
    t = np.arange(101) * 0.01
    c = np.exp(-t)
    system = build_integrated_volterra_operator(t, c)
    assert system.integrated[0] == 0.0  # H_0 = 0
    assert np.all(system.convolution[0, :] == 0.0)
    assert np.allclose(np.diag(system.convolution), 0.0)
    # w_0 = 1/2 endpoint weight on the first column
    assert np.allclose(system.convolution[1:, 0], 0.5 * system.dt * system.integrated[1:])
    # interior weights are 1
    assert np.allclose(system.convolution[5, 2], system.dt * system.integrated[3])
    assert np.allclose(np.triu(system.convolution), 0.0)


@pytest.mark.parametrize("n_basis", [12, 24, 32, 48])
def test_basis_partition_of_unity(n_basis):
    t = np.linspace(0.0, 2.0, 401)
    knots = make_knots(2.0, n_basis, dt=0.005)
    assert knots.size == n_basis + 4
    assert np.all(np.diff(knots) >= 0)
    basis = bspline_basis(t, knots, n_basis)
    assert basis.shape == (401, n_basis)
    assert np.max(np.abs(basis.sum(axis=1) - 1.0)) < 1e-12
    assert basis.min() >= -1e-15
    # clamped endpoints: first/last basis carry the endpoint values
    assert basis[0, 0] == pytest.approx(1.0)
    assert basis[-1, -1] == pytest.approx(1.0)


def test_knot_minimum_interior_gap():
    # ADR-004: interior gaps at least max(dt, 0.008 * t_max)
    for n_basis in (12, 24, 32, 48):
        knots = make_knots(2.0, n_basis, dt=0.005)
        interior = knots[4:-4]
        gaps = np.diff(np.concatenate([[0.0], interior, [2.0]]))
        assert gaps.min() >= 0.008 * 2.0 - 1e-12
        assert np.all(np.diff(interior) > 0)


def test_basis_local_support():
    t = np.linspace(0.0, 2.0, 401)
    knots = make_knots(2.0, 24, dt=0.005)
    basis = bspline_basis(t, knots, 24)
    # each basis function is nonzero on at most 4 knot intervals
    for j in range(24):
        support = t[basis[:, j] > 1e-14]
        assert support.size > 0
        assert support.max() - support.min() <= knots[j + 4] - knots[j] + 1e-9


def test_evaluate_kernel_constant_and_linear():
    t = np.linspace(0.0, 3.0, 301)
    knots = make_knots(3.0, 24, dt=0.01)
    assert np.allclose(evaluate_kernel(t, knots, np.full(24, 2.5)), 2.5)
    # Greville abscissae reproduce linear functions exactly
    greville = np.array([knots[i + 1 : i + 4].mean() for i in range(24)])
    assert np.allclose(evaluate_kernel(t, knots, 1.0 + 2.0 * greville), 1.0 + 2.0 * t)


def test_second_difference_matrix():
    d2 = second_difference_matrix(6)
    assert d2.shape == (4, 6)
    assert np.array_equal(d2[0], [1, -2, 1, 0, 0, 0])
    assert np.allclose(d2 @ np.arange(6.0), 0.0)  # linear sequences in nullspace
    assert np.allclose(d2 @ np.ones(6), 0.0)


def test_design_matrix_matches_loop_oracle():
    n, dt, m = 40, 0.05, 12
    t = np.arange(n) * dt
    c = np.exp(-0.5 * t) * np.cos(t)
    system = build_integrated_volterra_operator(t, c)
    knots = make_knots(t[-1], m, dt=dt)
    basis = bspline_basis(t, knots, m)
    x = design_matrix(system, basis)
    _, a_oracle = oracle_system(t, c)
    x_oracle = np.zeros((n, m))
    for i in range(n):
        for j in range(m):
            x_oracle[i, j] = sum(a_oracle[i, k] * basis[k, j] for k in range(n))
    assert np.max(np.abs(x - x_oracle)) <= 1e-10
