"""Compare trading conventions on the published v0.3.0 market report.

Run python -m microalpha.rebalance REPORT_DIR with an authorized local report.
Only the recorded positions and returns enter this retrospective comparison.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from .market_replay import _paired_indices, _paired_intervals

# Public SHA-256 digests of docs/assets/market_case/receipt.json.
# The generator's finite-value check changed, but all nine report files match.
_RECEIPTS = {
    "ee8fd20013c3469809c0b4054d61fa85db5eafe62de0551548c5595427bca1d1",  # pragma: allowlist secret
    "36b91b72b9d7898c9cc331be41e36eb476cac4f0d32736012540ae140bf676d9",  # pragma: allowlist secret
}
_REFERENCE_SIZE = 1_000_000.0
_VOLUME = 20_000_000_000.0


def _read(path: Path, digest: str) -> bytes:
    if not path.is_file():
        raise ValueError(f"missing report file: {path.name}")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"{path.name} does not match the July 2026 report")
    return data


def load_report(root: Path) -> tuple[pd.DataFrame, float, str]:
    """Verify the receipt and both files needed for the comparison."""
    raw = (root / "receipt.json").read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest not in _RECEIPTS:
        raise ValueError("receipt.json does not match the July 2026 report")
    manifest = json.loads(raw)["artifacts"]
    metrics = json.loads(_read(root / "metrics.json", manifest["metrics.json"]))
    ledger = _read(root / "daily.csv", manifest["daily.csv"])
    daily = pd.read_csv(
        io.BytesIO(ledger),
        usecols=[
            "date",
            "market",
            "rf",
            "executed_weight",
            "gross_return",
            "strategy_net",
            "static_risk_matched",
            "turnover",
            "total_cost",
        ],
    )
    return daily, float(metrics["static_risk_matched"]["weight"]), digest


@dataclass(frozen=True)
class Terms:
    cost_multiple: float = 1.0
    funding_bp: float = 0.0
    varying_size: bool = False
    start_invested: bool = False


def trade(
    before: float, target: float, size: float, multiple: float
) -> tuple[float, float]:
    """Return signed stock trade and its cost, both per dollar before trading."""
    # The target is a fraction of what remains once the fee is paid.
    if not (0 <= before and 0 <= target and 0 < size and 0 <= multiple):
        raise ValueError("invalid holdings, account size or cost multiple")
    fee = 0.0
    for _ in range(16):
        change = target * (1.0 - fee) - before
        amount = abs(change)
        impact = 10.0 * math.sqrt(amount * size / _VOLUME)
        revised = amount * (0.35 + 0.50 + impact) * multiple / 10_000.0
        if 0.0 <= revised < 1.0 and abs(revised - fee) <= 1e-16:
            return change, revised
        fee = revised
    raise ArithmeticError("could not fund a rebalance at the requested weight")


@dataclass(frozen=True)
class Account:
    returns: np.ndarray
    turnover: np.ndarray | None = None
    fees: np.ndarray | None = None

    def summary(self, cash: np.ndarray) -> dict[str, float]:
        if cash.shape != self.returns.shape:
            raise ValueError("cash and fund returns must cover the same dates")
        wealth = np.r_[1.0, np.cumprod(1.0 + self.returns)]
        excess = self.returns - cash
        annual = 252 / len(cash)
        scale = excess.std(ddof=1) if len(cash) > 1 else 0.0
        if not scale > 1e-14:
            raise ValueError("Sharpe ratio requires variation in excess returns")
        result = {
            "compound_return": float(wealth[-1] ** annual - 1.0),
            "drawdown": float(np.min(wealth / np.maximum.accumulate(wealth)) - 1.0),
            "sharpe_over_cash": float(math.sqrt(252) * excess.mean() / scale),
        }
        if self.turnover is not None and self.fees is not None:
            result["annual_turnover"] = float(annual * self.turnover.sum())
            result["annual_cost_bp"] = float(annual * self.fees.sum() * 10_000)
        return result


def account(
    market: np.ndarray,
    cash: np.ndarray,
    target: np.ndarray,
    terms: Terms,
    *,
    trade_on: np.ndarray | None = None,
) -> Account:
    """Trade before each return. On nontrading dates carry both holdings."""
    n = len(market)
    if (
        not n
        or len(cash) != n
        or len(target) != n
        or (trade_on is not None and len(trade_on) != n)
    ):
        raise ValueError("expected equal nonempty histories")
    if terms.funding_bp < 0 or not np.all(np.isfinite(market) & (market >= -1)):
        raise ValueError("invalid funding cost or stock return")
    net, volume, fees = np.empty((3, n))
    before = float(target[0]) if terms.start_invested else 0.0
    capital = _REFERENCE_SIZE
    for t in range(n):
        size = capital if terms.varying_size else _REFERENCE_SIZE
        weight = float(target[t]) if trade_on is None or trade_on[t] else before
        change, fee = trade(before, weight, size, terms.cost_multiple)
        borrowing = max(weight - 1.0, 0.0) * terms.funding_bp / (252 * 10_000)
        growth = 1.0 + cash[t] + weight * (market[t] - cash[t]) - borrowing
        if not (math.isfinite(growth) and growth > 0.0):
            raise ArithmeticError("nonpositive or invalid account balance")
        net[t] = (1.0 - fee) * growth - 1.0
        volume[t] = abs(change)
        fees[t] = fee
        capital *= 1.0 + net[t]
        before = weight * (1.0 + market[t]) / growth
    return Account(net, volume, fees)


def timing(
    dates: np.ndarray,
    market: np.ndarray,
    cash: np.ndarray,
    targets: np.ndarray,
    fixed: float,
) -> dict:
    """Delay only the target. All accounts start in cash on the same later date."""
    weights = {
        "daily": targets[1:],
        "delayed": targets[:-1],
        "fixed": np.full(len(cash) - 1, fixed),
        "market": np.ones(len(cash) - 1),
    }
    paths = {
        name: account(market[1:], cash[1:], w, Terms()) for name, w in weights.items()
    }
    names = ("daily", "delayed", "fixed")
    logs = np.log1p(np.column_stack([paths[k].returns for k in names]))
    # Keep the original holdings across years. The chart omits contributions,
    # never the observations that set later positions.
    years = np.array([d[:4] for d in dates[1:]])
    periods = {}
    for year in sorted(set(years)):
        mask = years == year
        values = np.expm1(logs[mask].sum(axis=0))
        periods[str(year)] = {
            "sessions": int(mask.sum()),
            **dict(zip(names, values.tolist())),
        }

    # The first omission changed the ranking. Start again in cash after that
    # year, paying for entry while retaining the pre-existing signal history.
    start = int((years == years[0]).sum())
    fresh = {}
    if len(years) - start >= 2:
        fresh = {
            "from": str(dates[start + 1]),
            "sessions": len(years) - start,
            **{
                name: account(
                    market[start + 1 :], cash[start + 1 :], w[start:], Terms()
                ).summary(cash[start + 1 :])
                for name, w in {
                    **weights,
                    "no_borrowing": np.minimum(weights["daily"], 1.0),
                }.items()
            },
        }
    exposure = weights["daily"][:start]
    opening = {
        "mean_weight": float(exposure.mean()),
        "sessions_over_one": int((exposure > 1).sum()),
        "market_return": float(np.prod(1.0 + paths["market"].returns[:start]) - 1.0),
        "unlevered_return": float(
            np.prod(
                1.0
                + account(
                    market[1 : 1 + start],
                    cash[1 : 1 + start],
                    np.minimum(1.0, exposure),
                    Terms(),
                ).returns
            )
            - 1.0
        ),
    }

    pairs = [(0, 1), (0, 2), (1, 2)]
    intervals = {}
    for length in (5, 15, 60):
        draws = np.concatenate(
            [
                np.expm1(252 * logs[i].mean(axis=1))
                for i in _paired_indices(len(logs), length)
            ]
        )
        intervals[str(length)] = {
            f"{names[i]}_minus_{names[j]}": np.quantile(
                draws[:, i] - draws[:, j], [0.025, 0.975]
            ).tolist()
            for i, j in pairs
        }
    return {
        "sessions": len(logs),
        "dates": [str(dates[1]), str(dates[-1])],
        **{k: v.summary(cash[1:]) for k, v in paths.items()},
        "period_returns": periods,
        "opening_year": opening,
        "fresh_start": fresh,
        "paired_cagr_gaps_95": intervals,
    }


def compare(daily: pd.DataFrame, fixed: float) -> dict:
    """Evaluate the stated alternatives without searching for a winning rule."""
    cash = daily.rf.to_numpy(float)
    market = daily.market.to_numpy(float)
    targets = daily.executed_weight.to_numpy(float)
    dates = daily.date.to_numpy(str)
    original = {
        "daily": Account(
            daily.strategy_net.to_numpy(float),
            daily.turnover.to_numpy(float),
            daily.total_cost.to_numpy(float),
        ),
        "fixed": Account(daily.static_risk_matched.to_numpy(float)),
        "market": Account(market),
    }
    paths = {
        name: account(market, cash, w, Terms())
        for name, w in (
            ("daily", targets),
            ("fixed", np.full(len(cash), fixed)),
            ("market", np.ones(len(cash))),
        )
    }
    output = {
        "sessions": len(cash),
        "dates": [str(dates[0]), str(dates[-1])],
        "fixed_weight": fixed,
        "recorded": {k: v.summary(cash) for k, v in original.items()},
        "after_drift": {k: v.summary(cash) for k, v in paths.items()},
        "paired_sharpe_95": _paired_intervals(
            np.column_stack(
                [paths[k].returns - cash for k in ("daily", "market", "fixed")]
            )
        ),
    }
    for name, terms in (
        ("already_invested", Terms(start_invested=True)),
        ("fivefold_cost", Terms(cost_multiple=5)),
        ("varying_size", Terms(varying_size=True)),
        ("zero_cost", Terms(cost_multiple=0)),
        ("borrowing_plus_100bp", Terms(funding_bp=100)),
        ("borrowing_plus_300bp", Terms(funding_bp=300)),
    ):
        output[name] = {
            k: account(market, cash, weights, terms).summary(cash)
            for k, weights in (
                ("daily", targets),
                ("fixed", np.full(len(cash), fixed)),
                ("market", np.ones(len(cash))),
            )
        }
    output["no_borrowing"] = account(
        market, cash, np.minimum(targets, 1.0), Terms()
    ).summary(cash)
    months = np.array([d[:7] for d in dates])
    output["monthly_fixed"] = account(
        market,
        cash,
        np.full(len(cash), fixed),
        Terms(),
        trade_on=np.r_[True, months[1:] != months[:-1]],
    ).summary(cash)
    output["fixed_rounding"] = [
        account(market, cash, np.full(len(cash), fixed + delta), Terms()).summary(cash)
        for delta in (-5e-7, 5e-7)
    ]
    output["timing"] = timing(dates, market, cash, targets, fixed)
    return output


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "report", type=Path, help="Local July 2026 market report directory"
    )
    args = cli.parse_args()
    try:
        daily, fixed, digest = load_report(args.report)
        result = {"receipt_sha256": digest, **compare(daily, fixed)}
    except (OSError, ValueError, ArithmeticError) as error:
        cli.error(str(error))
    print(json.dumps(result, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
