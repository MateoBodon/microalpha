"""Reporting helpers for cost sensitivity and metadata coverage."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

import pandas as pd
import yaml

from microalpha.manifest import load_manifest
from microalpha.market_metadata import SymbolMeta, load_symbol_meta
from microalpha.risk_stats import sharpe_stats

DEFAULT_MULTIPLIERS: tuple[float, ...] = (0.5, 1.0, 2.0)


@dataclass(frozen=True)
class RobustnessArtifacts:
    """Paths to generated robustness artifacts."""

    cost_sensitivity: Path
    metadata_coverage: Path


def write_robustness_artifacts(
    artifact_dir: Path | str, multipliers: Sequence[float] = DEFAULT_MULTIPLIERS
) -> RobustnessArtifacts:
    """Compute and persist robustness artifacts under ``artifact_dir``."""

    artifact_dir = Path(artifact_dir)
    cost = compute_cost_sensitivity(artifact_dir, multipliers=multipliers)
    cov = compute_metadata_coverage(artifact_dir)

    cost_path = artifact_dir / "cost_sensitivity.json"
    cov_path = artifact_dir / "metadata_coverage.json"

    cost_path.write_text(json.dumps(cost, indent=2), encoding="utf-8")
    cov_path.write_text(json.dumps(cov, indent=2), encoding="utf-8")

    return RobustnessArtifacts(cost_sensitivity=cost_path, metadata_coverage=cov_path)


# ---------------------------------------------------------------------------
# Cost sensitivity
# ---------------------------------------------------------------------------


def compute_cost_sensitivity(
    artifact_dir: Path | str,
    *,
    multipliers: Sequence[float] = DEFAULT_MULTIPLIERS,
    periods_per_year: int = 252,
) -> Mapping[str, object]:
    """Change trading costs on one account while holding every fill fixed.

    Additional charges reduce cash at the fill timestamp. Their dollar effect
    persists at every later mark. Borrowing fees stay in the original path.
    """
    folder = Path(artifact_dir)
    ledger = pd.read_csv(folder / "equity_curve.csv")
    if {"fold_id", "opening_cash", "local_equity"}.intersection(ledger):
        raise ValueError(
            "Cannot pool local costs across independently funded accounts."
        )
    stamps = pd.to_datetime(ledger["timestamp"])
    if (
        ledger.empty
        or stamps.isna().any()
        or not stamps.is_unique
        or not stamps.is_monotonic_increasing
    ):
        raise ValueError("Expected unique, ordered marks.")
    equity = ledger["equity"].astype(float)
    if any(not math.isfinite(e) or e <= 0 for e in equity):
        raise ValueError("Invalid equity.")
    returns = (
        ledger["returns"].astype(float)
        if "returns" in ledger
        else equity.pct_change().fillna(0.0)
    )
    if any(not math.isfinite(r) or r <= -1 for r in returns):
        raise ValueError("Invalid returns.")
    opening = equity.iloc[0] / (1 + returns.iloc[0])
    if not math.isfinite(opening) or opening <= 0:
        raise ValueError("Invalid opening value.")
    if not all(
        math.isclose(r, v, abs_tol=1e-12, rel_tol=1e-10)
        for r, v in zip(
            returns, equity / equity.shift(fill_value=opening) - 1, strict=True
        )
    ):
        raise ValueError("The return stream does not match the marks.")
    trades_df = _load_trades(_resolve_trades_path(folder))
    costs = pd.Series(0.0, index=stamps)
    commission_total = slippage_total = 0.0
    if not trades_df.empty:
        times = pd.to_datetime(trades_df["timestamp"])
        if not times.isin(stamps).all():
            raise ValueError("A fill does not have a corresponding equity mark.")
        fees = trades_df.get(
            "commission", pd.Series(0.0, index=trades_df.index)
        ).astype(float)
        slip = trades_df.get("slippage", pd.Series(0.0, index=trades_df.index)).astype(
            float
        )
        charges = (slip * trades_df["qty"].astype(float)).abs()
        if not all(math.isfinite(x) for x in [*fees, *charges]):
            raise ValueError("Expected finite transaction costs.")
        commission_total = float(fees.sum())
        slippage_total = float(charges.sum())
        costs = (fees + charges).groupby(times).sum().reindex(stamps, fill_value=0.0)
    running = costs.cumsum().to_numpy()
    borrow_total = None
    metrics_path = folder / "metrics.json"
    if metrics_path.exists():
        payload = json.loads(metrics_path.read_text(encoding="utf-8"))
        value = payload.get("borrow_cost_total", payload.get("borrow_total"))
        if value is not None:
            borrow_total = float(value)
            if not math.isfinite(borrow_total):
                raise ValueError("Expected finite borrowing costs.")
    base_metrics = _metrics_from_returns(returns, periods_per_year=periods_per_year)

    grid = []
    for multiplier in multipliers:
        if not math.isfinite(multiplier) or multiplier < 0:
            raise ValueError("Use finite, nonnegative cost multipliers.")
        marks = equity - (multiplier - 1) * running
        if any(not math.isfinite(x) or x <= 0 for x in marks):
            raise ValueError("Cost scenario exhausts the account.")
        adjusted_returns = marks / marks.shift(fill_value=opening) - 1
        metrics = _metrics_from_returns(
            adjusted_returns, periods_per_year=periods_per_year
        )
        cost_drag = (base_metrics["cagr"] - metrics["cagr"]) * 10_000.0
        grid.append(
            {
                "multiplier": float(multiplier),
                "final_equity": float(marks.iloc[-1]),
                "sharpe_ratio": metrics["sharpe_ratio"],
                "max_drawdown": metrics["max_drawdown"],
                "cagr": metrics["cagr"],
                "mar": metrics["mar"],
                "cost_drag_bps_per_year": float(cost_drag),
            }
        )

    return {
        "method": "ex_post_cost_scaling",
        "description": "Change commission and slippage at each fill. Quantities, later trades and borrowing charges remain fixed.",
        "multipliers": [float(m) for m in multipliers],
        "baseline": base_metrics,
        "grid": grid,
        "cost_basis": {
            "commission_total": float(commission_total),
            "slippage_total": float(slippage_total),
            "borrow_total": borrow_total,
            "total": float(commission_total + slippage_total + (borrow_total or 0.0)),
            "currency": "USD",
        },
    }


def _metrics_from_returns(
    returns: pd.Series, *, periods_per_year: int = 252
) -> Mapping[str, float]:
    if returns.empty:
        return {
            "sharpe_ratio": 0.0,
            "max_drawdown": 0.0,
            "cagr": 0.0,
            "mar": 0.0,
        }

    sharpe_summary = sharpe_stats(returns=returns, periods=periods_per_year, ddof=0)
    sharpe = float(sharpe_summary["sharpe"])

    curve = (1.0 + returns).cumprod()
    running_max = curve.cummax().clip(lower=1.0)
    drawdown = (running_max - curve) / running_max
    max_dd = float(drawdown.max() if not drawdown.empty else 0.0)

    years = max(len(returns) / periods_per_year, 1e-9)
    ending_value = float(curve.iloc[-1]) if not curve.empty else 1.0
    cagr = float(ending_value ** (1.0 / years) - 1.0)
    mar = float(cagr / max(max_dd, 1e-9)) if max_dd > 0 else 0.0

    return {
        "sharpe_ratio": sharpe,
        "max_drawdown": max_dd,
        "cagr": cagr,
        "mar": mar,
    }


# ---------------------------------------------------------------------------
# Metadata coverage
# ---------------------------------------------------------------------------


def compute_metadata_coverage(artifact_dir: Path | str) -> Mapping[str, object]:
    """Compute liquidity/financing metadata coverage for executed trades."""

    artifact_dir = Path(artifact_dir)
    config_path = _resolve_config_path(artifact_dir)
    config = _load_config(config_path) if config_path else {}
    receipt = load_manifest(artifact_dir, required=False) or {}
    details = receipt.get("config_summary", {})
    fixed = details.get("fixed_costs") if details.get("strict_daily") is True else None
    if fixed is not None and (
        type(fixed) is not bool or receipt.get("run_invalid") is not False
    ):
        raise ValueError("Cannot read coverage from an incomplete daily run.")
    # Strict validation requires all three fields for every symbol in the
    # panel. Never look up their availability again in today's working tree.
    meta_path = _resolve_meta_path(config_path, config) if fixed is None else None
    source = (
        "fixed input checked at run time"
        if fixed
        else (meta_path.name if meta_path else None)
    )

    symbol_meta = {}
    if meta_path and meta_path.exists():
        symbol_meta = load_symbol_meta(meta_path)

    trades_path = _resolve_trades_path(artifact_dir)
    trades_df = _load_trades(trades_path)
    if trades_df.empty:
        return {
            "meta_source": source,
            "coverage": {},
            "totals": {},
            "fallback_top": [],
            "defaults": _extract_defaults(config),
            "note": "No trades available for coverage calculation.",
        }

    trades_df["notional"] = trades_df["price"].abs() * trades_df["qty"].abs()
    # A sale may just reduce a long. Only quantity beyond flat opens a short.
    outstanding: dict[str, float] = {}
    added = []
    for fill in trades_df.to_dict("records"):
        name = str(fill["symbol"]).upper()
        old = outstanding.get(name, 0.0)
        q, price = float(fill["qty"]), float(fill["price"])
        new = old + q
        if not all(math.isfinite(x) for x in (price, q, new)) or price <= 0:
            raise ValueError("Invalid signed fill.")
        if "inventory" in fill and not math.isclose(
            float(fill["inventory"]), new, rel_tol=0.0, abs_tol=1e-8
        ):
            raise ValueError("Inventory does not reconcile from a flat start.")
        added.append(max(0.0, -new - max(0.0, -old)) * price)
        outstanding[name] = new
    trades_df["short_added"] = added
    coverage_records: list[dict[str, object]] = []
    for row in trades_df.itertuples(index=False):
        symbol = str(getattr(row, "symbol")).upper()
        meta = symbol_meta.get(symbol, SymbolMeta())
        coverage_records.append(
            {
                "symbol": symbol,
                "notional": float(getattr(row, "notional")),
                "short_added": float(getattr(row, "short_added")),
                "has_adv": fixed if fixed is not None else meta.adv is not None,
                "has_spread": (
                    fixed if fixed is not None else meta.spread_bps is not None
                ),
                "has_borrow": (
                    fixed
                    if fixed is not None
                    else meta.borrow_fee_annual_bps is not None
                ),
            }
        )

    frame = pd.DataFrame(coverage_records)
    total_notional = float(frame["notional"].sum())
    short_notional = float(frame["short_added"].sum())

    def _pct(mask: pd.Series) -> float | None:
        denom = total_notional
        if denom <= 0:
            return None
        return float(frame.loc[mask, "notional"].sum() / denom)

    adv_pct = _pct(frame["has_adv"])
    spread_pct = _pct(frame["has_spread"])
    borrow_pct = (
        float(frame.loc[frame["has_borrow"], "short_added"].sum() / short_notional)
        if short_notional > 0
        else None
    )

    missing = (
        frame.assign(
            missing_adv=~frame["has_adv"],
            missing_spread=~frame["has_spread"],
            missing_borrow=(frame["short_added"] > 0) & ~frame["has_borrow"],
        )
        .groupby("symbol")[
            ["notional", "missing_adv", "missing_spread", "missing_borrow"]
        ]
        .agg(
            notional_missing_adv=("missing_adv", "sum"),
            notional_missing_spread=("missing_spread", "sum"),
            notional_missing_borrow=("missing_borrow", "sum"),
            trade_notional=("notional", "sum"),
        )
    )
    missing = missing.sort_values("trade_notional", ascending=False)

    fallback_top: list[dict[str, object]] = []
    for sym, details in missing.iterrows():
        if len(fallback_top) == 10:
            break
        if not any(
            details[k]
            for k in (
                "notional_missing_adv",
                "notional_missing_spread",
                "notional_missing_borrow",
            )
        ):
            continue
        fallback_top.append(
            {
                "symbol": sym,
                "missing_adv_trades": int(details["notional_missing_adv"]),
                "missing_spread_trades": int(details["notional_missing_spread"]),
                "missing_borrow_trades": int(details["notional_missing_borrow"]),
            }
        )

    return {
        "meta_source": source,
        "coverage": {
            "pct_notional_with_adv": adv_pct,
            "pct_notional_with_spread": spread_pct,
            "pct_short_notional_with_borrow_fee": borrow_pct,
        },
        "totals": {
            "total_notional": total_notional,
            "short_notional": short_notional,
            "trades": int(len(frame)),
        },
        "fallback_top": fallback_top,
        "defaults": _extract_defaults(config),
        "note": (
            "Borrow coverage counts only newly opened or increased shorts, using signed fills from a flat start. A sale of a long position does not require borrowing."
        ),
    }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _load_trades(trades_path: Path) -> pd.DataFrame:
    if trades_path.suffix == ".jsonl":
        records = []
        with trades_path.open("r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                records.append(json.loads(line))
        return pd.DataFrame(records)

    return pd.read_csv(trades_path)


def _resolve_trades_path(artifact_dir: Path) -> Path:
    for candidate in ("trades.jsonl", "trades.csv"):
        path = artifact_dir / candidate
        if path.exists():
            return path
    raise FileNotFoundError(f"No trades log found under {artifact_dir}")


def _resolve_config_path(artifact_dir: Path) -> Path | None:
    # Prefer a YAML copy saved alongside the artifacts.
    yaml_files = list(artifact_dir.glob("*.yaml")) + list(artifact_dir.glob("*.yml"))
    return yaml_files[0] if yaml_files else None


def _load_config(config_path: Path) -> Mapping[str, object]:
    with config_path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def _resolve_meta_path(
    config_path: Path | None, config: Mapping[str, object]
) -> Path | None:
    meta_value = None
    if isinstance(config, Mapping):
        meta_value = config.get("meta_path") or config.get("meta")
        if meta_value is None:
            template = config.get("template")
            if isinstance(template, Mapping):
                meta_value = template.get("meta_path")
    if meta_value is None:
        return None

    candidate = Path(str(meta_value)).expanduser()
    if candidate.is_absolute() and candidate.exists():
        return candidate

    if config_path is not None:
        rel = (config_path.parent / candidate).resolve()
        if rel.exists():
            return rel

    repo_rel = (Path.cwd() / candidate).resolve()
    if repo_rel.exists():
        return repo_rel
    return candidate


def _extract_defaults(config: Mapping[str, object]) -> Mapping[str, float | None]:
    def _from_exec(key: str, default: float | None = None) -> float | None:
        exec_block = config.get("exec") if isinstance(config, Mapping) else None
        if isinstance(exec_block, Mapping):
            slippage = exec_block.get("slippage")
            if isinstance(slippage, Mapping):
                value = slippage.get(key)
                return float(value) if value is not None else default
        return default

    return {
        "default_adv": _from_exec("default_adv"),
        "default_spread_bps": _from_exec("default_spread_bps"),
        "spread_floor_multiplier": _from_exec("spread_floor_multiplier"),
    }
