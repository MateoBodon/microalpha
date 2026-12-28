"""Portfolio allocators using covariance information."""

from __future__ import annotations

from typing import Mapping, Sequence, Tuple

import numpy as np
import pandas as pd

__all__ = ["risk_parity", "lw_min_var", "budgeted_allocator"]


def risk_parity(
    cov: pd.DataFrame | np.ndarray,
    *,
    tol: float = 1e-8,
    max_iter: int = 10_000,
    ridge: float = 1e-8,
    initial: Sequence[float] | None = None,
) -> pd.Series:
    """Long-only equal risk contributions for cov + ridge * I.

    The ridge is in covariance units. The tolerance bounds the largest
    relative departure from the mean contribution for the returned weights.
    The regularized covariance must be numerically positive definite.
    Result attrs report that error and the number of Newton steps.
    Invalid data raise ValueError. An uncertified solve raises RuntimeError.
    """

    if not np.isfinite(tol) or tol <= 0 or not np.isfinite(ridge) or ridge < 0:
        raise ValueError("Require finite positive tolerance and nonnegative ridge.")
    if (
        not isinstance(max_iter, (int, np.integer))
        or isinstance(max_iter, bool)
        or max_iter <= 0
    ):
        raise ValueError("max_iter must be a positive integer.")
    if np.iscomplexobj(cov) or np.iscomplexobj(initial):
        raise ValueError("Covariance and starting weights must be real.")
    frame = _as_dataframe(cov)
    if not frame.index.is_unique or not frame.index.equals(frame.columns):
        raise ValueError("Covariance needs matching, unique row and column labels.")
    n = len(frame)
    if n == 0:
        return pd.Series(dtype=float)

    matrix = frame.to_numpy(dtype=float, copy=True)
    if not np.isfinite(matrix).all() or not np.allclose(
        matrix, matrix.T, rtol=8 * np.finfo(float).eps, atol=0.0
    ):
        raise ValueError("Covariance must be finite and symmetric.")
    variance = np.diag(matrix).copy()
    if (variance < 0).any() or matrix[variance == 0].any():
        raise ValueError("Invalid variance or nonzero covariance at zero variance.")

    # Validate before adding ridge, in units of standard deviations.
    raw_scale = np.sqrt(np.where(variance > 0, variance, 1.0))
    with np.errstate(over="ignore"):
        raw = matrix / raw_scale[:, None] / raw_scale
    eps = 32 * n * np.finfo(float).eps
    if np.max(np.abs(raw)) > 1 + eps:
        raise ValueError("Covariance must be positive semidefinite.")
    smallest = np.linalg.eigvalsh(0.5 * (raw + raw.T))[0]
    if smallest < -eps:
        raise ValueError("Covariance must be positive semidefinite.")
    with np.errstate(over="ignore"):
        variance += ridge
    if not np.isfinite(variance).all() or (variance <= 0).any():
        raise ValueError("Regularized variances must be positive and finite.")
    np.fill_diagonal(matrix, variance)
    scale = np.sqrt(variance)
    corr = matrix / scale[:, None] / scale
    corr = 0.5 * (corr + corr.T)
    np.fill_diagonal(corr, 1.0)
    if smallest <= eps and (not ridge or np.linalg.eigvalsh(corr)[0] <= eps):
        raise ValueError("Numerically singular covariance requires a larger ridge.")

    x = np.ones(n)
    if initial is not None:
        start: np.ndarray = np.asarray(initial, dtype=float)
        if (
            start.shape != (n,)
            or not np.isfinite(start).all()
            or (start < 0).any()
            or not start.any()
        ):
            raise ValueError(
                "Initial weights must be finite, nonnegative, nonzero and match size."
            )
        x = (start / start.max()) * (scale / scale.max())
        x = np.maximum(x, np.finfo(float).eps)

    x *= np.sqrt(n / float(x @ (corr @ x)))

    # Minimize x' C x / 2 - sum(log x) for x > 0 in volatility units.
    # In relative coordinates the Hessian is I + diag(x) C diag(x).
    # It dominates I, so the Newton decrement bounds every relative step.
    error = np.inf
    absolute_corr = np.abs(corr)
    for step in range(max_iter + 1):
        weights = x / scale
        weights /= weights.sum()
        # Verify the returned allocation in volatility units. Renormalizing
        # prevents false success when products in covariance units underflow.
        y = weights * scale
        y /= y.max()
        risk = y * (corr @ y)
        mean = float(risk.mean())
        if mean > 0:
            error = float(np.max(np.abs(risk / mean - 1.0)))
            if (risk > 0).all() and (weights > 0).all():
                # Cancellation can erase the small net risk of a near hedge.
                noise = (
                    (n + 4)
                    * np.finfo(float).eps
                    * float(np.max(y * (absolute_corr @ y)))
                    / mean
                )
                if error <= noise and noise >= tol:
                    raise RuntimeError(
                        "Risk parity tolerance unresolved at this precision."
                    )
                if error + noise <= tol:
                    result = pd.Series(weights, index=frame.index, name="weight")
                    result.attrs.update(iterations=step, max_relative_risk_error=error)
                    return result
        if step == max_iter:
            break

        gradient = x * (corr @ x) - 1.0
        hessian = x[:, None] * corr * x
        hessian.flat[:: n + 1] += 1.0
        try:
            direction = np.linalg.solve(hessian, gradient)
        except np.linalg.LinAlgError as exc:
            raise RuntimeError("Risk parity Newton solve failed.") from exc
        decrement = np.sqrt(max(float(gradient @ direction), 0.0))
        updated = x * (1.0 - direction / (1.0 + decrement))
        if (
            not np.isfinite(updated).all()
            or (updated <= 0).any()
            or np.array_equal(updated, x)
        ):
            break
        x = updated

    raise RuntimeError(
        f"Risk parity failed after {step} steps (relative risk error {error:.3g})."
    )


def lw_min_var(
    returns: pd.DataFrame | np.ndarray,
    *,
    allow_short: bool = False,
    epsilon: float = 1e-6,
    return_cov: bool = False,
) -> pd.Series | Tuple[pd.Series, pd.DataFrame]:
    """Ledoit–Wolf shrinkage min-variance allocator."""

    returns_df = _as_dataframe(returns, columns_first=True)
    if returns_df.empty:
        weights = pd.Series(dtype=float)
        return (weights, returns_df) if return_cov else weights

    cov_shrink = _ledoit_wolf_cov(returns_df.to_numpy(dtype=float))
    cov_df = pd.DataFrame(
        cov_shrink, index=returns_df.columns, columns=returns_df.columns
    )
    allocation = _min_var_weights(
        cov_df.to_numpy(), allow_short=allow_short, epsilon=epsilon
    )
    weights_series = pd.Series(allocation, index=cov_df.index, name="weight")

    if return_cov:
        return weights_series, cov_df
    return weights_series


def budgeted_allocator(
    signals: Mapping[str, float] | pd.Series,
    cov: pd.DataFrame | np.ndarray,
    *,
    total_budget: float = 1.0,
    ridge: float = 1e-8,
    risk_model: str = "risk_parity",
    returns: pd.DataFrame | None = None,
    allow_short: bool = False,
    fallback_to_equal: bool = True,
) -> pd.Series:
    """Allocate capital across long/short sleeves using risk parity within each bucket."""

    signal_series = _as_series(signals)
    cov_df = _as_dataframe(cov)
    signal_series = signal_series.reindex(cov_df.index).fillna(0.0)

    long_signals = signal_series[signal_series > 0.0]
    short_signals = signal_series[signal_series < 0.0]
    total_signal = float(long_signals.sum() - short_signals.sum())
    if total_signal <= 0:
        total_signal = float(long_signals.abs().sum() + short_signals.abs().sum())
    total_signal = max(total_signal, 1e-12)

    long_budget = (
        total_budget * float(long_signals.sum()) / total_signal
        if not long_signals.empty
        else 0.0
    )
    short_budget = (
        total_budget * float(short_signals.abs().sum()) / total_signal
        if not short_signals.empty
        else 0.0
    )

    weights = pd.Series(0.0, index=cov_df.index, name="weight")

    if not long_signals.empty:
        cov_long = cov_df.loc[long_signals.index, long_signals.index]
        rp_long = _bucket_weights(
            cov_long,
            ridge=ridge,
            risk_model=risk_model,
            returns=None if returns is None else returns[long_signals.index],
            allow_short=allow_short,
            fallback_to_equal=fallback_to_equal,
        )
        weights.loc[rp_long.index] = rp_long * long_budget

    if not short_signals.empty:
        cov_short = cov_df.loc[short_signals.index, short_signals.index]
        rp_short = _bucket_weights(
            cov_short,
            ridge=ridge,
            risk_model=risk_model,
            returns=None if returns is None else returns[short_signals.index],
            allow_short=allow_short,
            fallback_to_equal=fallback_to_equal,
        )
        weights.loc[rp_short.index] = -rp_short * short_budget

    return weights


# ---------------------------------------------------------------------------
# Helpers


def _as_dataframe(
    data: pd.DataFrame | np.ndarray | Mapping[str, Mapping[str, float]],
    *,
    columns_first: bool = False,
) -> pd.DataFrame:
    if isinstance(data, pd.DataFrame):
        return data.astype(float)
    if isinstance(data, np.ndarray):
        arr = np.asarray(data, dtype=float)
        if arr.ndim != 2:
            raise ValueError("Covariance/returns array must be 2-dimensional.")
        index = pd.RangeIndex(arr.shape[0])
        if columns_first and arr.shape[0] < arr.shape[1]:
            arr = arr.T
            index = pd.RangeIndex(arr.shape[0])
        return pd.DataFrame(arr, index=index)
    # Mapping of mappings
    frame = pd.DataFrame(data).astype(float)
    return frame


def _as_series(data: Mapping[str, float] | pd.Series) -> pd.Series:
    if isinstance(data, pd.Series):
        return data.astype(float)
    return pd.Series(data, dtype=float)


def _ledoit_wolf_cov(returns: np.ndarray) -> np.ndarray:
    if returns.ndim != 2:
        raise ValueError("Returns array must be 2-dimensional.")
    t, n = returns.shape
    if t < 2:
        raise ValueError("At least two observations required for covariance.")

    X = returns - returns.mean(axis=0, keepdims=True)
    sample = (X.T @ X) / (t - 1)
    mu = np.trace(sample) / n
    prior = mu * np.eye(n)

    # Compute estimator components
    X2 = X**2
    phi_mat = (X2.T @ X2) / (t - 1) - sample**2
    phi = phi_mat.sum()
    gamma = np.linalg.norm(sample - prior, ord="fro") ** 2
    kappa = phi / gamma if gamma > 0 else 0.0
    shrinkage = max(0.0, min(1.0, kappa / t))

    cov = shrinkage * prior + (1.0 - shrinkage) * sample
    return cov


def _min_var_weights(
    cov: np.ndarray,
    *,
    allow_short: bool,
    epsilon: float,
) -> np.ndarray:
    n = cov.shape[0]
    cov_reg = cov + np.eye(n) * epsilon
    inv_cov = np.linalg.pinv(cov_reg)
    ones = np.ones(n)
    raw = inv_cov @ ones
    denom = float(ones @ raw)
    if abs(denom) < 1e-12:
        weights = np.full(n, 1.0 / n)
    else:
        weights = raw / denom

    if not allow_short:
        weights = np.clip(weights, 0.0, None)
        s = weights.sum()
        if s <= 0:
            weights = np.full(n, 1.0 / n)
        else:
            weights /= s
    return weights


def _bucket_weights(
    cov: pd.DataFrame,
    *,
    ridge: float,
    risk_model: str,
    returns: pd.DataFrame | None,
    allow_short: bool,
    fallback_to_equal: bool,
) -> pd.Series:
    method = risk_model.lower()
    if method in {"risk_parity", "rp", "budgeted_rp"}:
        return risk_parity(cov, ridge=ridge)
    if method in {"lw_min_var", "ledoit_wolf", "lw"}:
        if returns is None:
            raise ValueError("returns data required for Ledoit–Wolf allocation.")
        try:
            weights = lw_min_var(returns, allow_short=allow_short)
        except ValueError:
            if not fallback_to_equal:
                raise
            n = cov.shape[0]
            return pd.Series(np.full(n, 1.0 / n), index=cov.index)
        if not isinstance(weights, pd.Series):
            raise TypeError("Expected a weight vector.")
        return weights.reindex(cov.index).fillna(0.0)
    if method in {"equal", "ew"}:
        n = cov.shape[0]
        return pd.Series(np.full(n, 1.0 / n), index=cov.index)
    raise ValueError(f"Unsupported risk model '{risk_model}'")
