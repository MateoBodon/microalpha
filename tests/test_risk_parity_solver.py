"""Synthetic equal-risk controls. No market observations are required."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from microalpha.allocators import budgeted_allocator, risk_parity


@pytest.mark.parametrize("factor", [1e-300, 1e-18, 1.0, 1e250])
def test_diagonal_inverse_volatility_at_any_scale(factor):
    cov = np.diag([1.0, 4.0, 9.0]) * factor
    weights = risk_parity(cov, ridge=0)
    # Full proportional updates alternate between equal and inverse variance.
    np.testing.assert_allclose(weights, np.array([6, 3, 2]) / 11, rtol=1e-12)
    assert weights.attrs["max_relative_risk_error"] <= 1e-8


@pytest.mark.parametrize("rho", [-0.999999, -0.5, 0.0, 0.999999])
def test_two_assets_share_cross_term(rho):
    # The common cross product drops out of the contribution difference.
    cov = np.array([[1.0, 2 * rho], [2 * rho, 4.0]])
    np.testing.assert_allclose(risk_parity(cov, ridge=0), [2 / 3, 1 / 3])


def test_signed_covariance_with_known_positive_solution_and_labels():
    # The rows of B sum to one. Cov = diag(1/u) B diag(1/u) makes
    # u_i (Cov u)_i exactly one even with negative correlations.
    u = np.array([2.0, 3.0, 7.0])
    b = np.array([[1.3, -0.4, 0.1], [-0.4, 1.6, -0.2], [0.1, -0.2, 1.1]])
    labels = ["C", "A", "B"]
    cov = pd.DataFrame(b / np.outer(u, u), index=labels, columns=labels)
    initial = np.array([0.6, 0.1, 0.3])
    weights = risk_parity(cov, initial=initial, ridge=0, tol=1e-10)
    assert list(weights.index) == labels and weights.name == "weight"
    np.testing.assert_allclose(weights, u / u.sum(), rtol=1e-10)
    np.testing.assert_array_equal(initial, [0.6, 0.1, 0.3])
    rc = weights * (cov @ weights)
    assert np.max(np.abs(rc / rc.mean() - 1)) <= 1e-10
    assert 0 < weights.attrs["iterations"] < 50
    with pytest.raises(RuntimeError, match="Risk parity"):
        risk_parity(cov, max_iter=1, ridge=0, tol=1e-10)


def test_rank_deficiency_requires_effective_ridge():
    raw = np.array([[1.0, -2.0], [-2.0, 4.0]])
    with pytest.raises(ValueError, match="ridge"):
        risk_parity(raw, ridge=0)
    weights = risk_parity(raw, ridge=0.25)
    reference = 1 / np.sqrt([1.25, 4.25])
    np.testing.assert_allclose(weights, reference / reference.sum())
    np.testing.assert_array_equal(raw, [[1.0, -2.0], [-2.0, 4.0]])


def test_nearly_hedged_portfolio_cannot_claim_uncertain_precision():
    loading = np.array([-1.5, 1.0, -1.0])
    raw = np.outer(loading, loading)
    with pytest.raises(RuntimeError, match="Risk parity"):
        risk_parity(raw, ridge=1e-8, max_iter=100)
    weights = risk_parity(raw, ridge=1e-4)
    risk = weights.values * ((raw + 1e-4 * np.eye(3)) @ weights.values)
    assert np.max(np.abs(risk / risk.mean() - 1)) < 1e-8


@pytest.mark.parametrize(
    "bad",
    [
        np.ones((2, 3)),
        np.array([[1.0, np.nan], [np.nan, 2.0]]),
        np.array([[1.0, 0.0], [0.1, 1.0]]),
        np.array([[1.0, 1.1], [1.1, 1.0]]),
        np.array([[1.0, -0.6, -0.6], [-0.6, 1.0, -0.6], [-0.6, -0.6, 1.0]]),
        np.array([[0.0, 0.3], [0.3, 1.0]]),
        pd.DataFrame(np.eye(2), index=["A", "B"], columns=["B", "A"]),
        pd.DataFrame(np.eye(2), index=["A", "A"], columns=["A", "A"]),
    ],
)
def test_invalid_covariances_are_not_repaired_by_ridge(bad):
    with pytest.raises(ValueError):
        risk_parity(bad, ridge=5)


@pytest.mark.parametrize(
    "options",
    [
        {"ridge": -1.0},
        {"tol": 0},
        {"max_iter": 0},
        {"max_iter": 2.5},
        {"initial": [1.0]},
        {"initial": [1.0, np.nan]},
        {"initial": [1.0, -1.0]},
    ],
)
def test_invalid_solver_controls(options):
    with pytest.raises(ValueError):
        risk_parity(np.eye(2), **options)


def test_risk_parity_applies_within_sleeves():
    names = list("ABCD")
    cov = pd.DataFrame(np.diag([1.0, 4.0, 4.0, 36.0]), index=names, columns=names)
    out = budgeted_allocator(
        dict(zip(names, [1.0, 2.0, -1.0, -1.0])), cov, risk_model="budgeted_rp", ridge=0
    )
    np.testing.assert_allclose(out, [0.4, 0.2, -0.3, -0.1], rtol=1e-12)
