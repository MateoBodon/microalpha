"""Markdown summary generator for Microalpha artifacts."""

from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
from typing import Mapping, Sequence

import pandas as pd

from microalpha.reporting.baselines import (
    BASELINE_LABELS,
    compute_baseline_metrics,
    compute_baselines,
    load_baseline_status,
    plot_baseline_overlay,
    render_baseline_table,
)

DEFAULT_OUTPUT = Path("reports/summaries/flagship_mom.md")
DEFAULT_TITLE = "Flagship Momentum Case Study"


def _load_json(path: Path) -> Mapping[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_integrity(artifact_dir: Path) -> Mapping[str, object] | None:
    integrity_path = artifact_dir / "integrity.json"
    if not integrity_path.exists():
        return None
    try:
        return _load_json(integrity_path)
    except Exception:
        return None


def _load_manifest(artifact_dir: Path) -> Mapping[str, object] | None:
    manifest_path = artifact_dir / "manifest.json"
    if not manifest_path.exists():
        return None
    try:
        return _load_json(manifest_path)
    except Exception:
        return None


def _unsafe_banner(manifest_payload: Mapping[str, object] | None) -> list[str]:
    if not manifest_payload or not manifest_payload.get("unsafe_execution", False):
        return []
    reasons = manifest_payload.get("unsafe_reasons") or []
    reason_text = ""
    if isinstance(reasons, list) and reasons:
        reason_text = ", ".join(str(reason) for reason in reasons)
    if not reason_text:
        reason_text = "same-bar execution enabled"
    return [
        "## UNSAFE / NOT LEAKAGE-SAFE",
        "",
        f"Results are not leakage-safe ({reason_text}).",
        "",
    ]


def _render_non_degenerate(manifest_payload: Mapping[str, object] | None) -> list[str]:
    if not manifest_payload:
        return []
    wf_payload = manifest_payload.get("walkforward")
    if not isinstance(wf_payload, Mapping):
        return []
    constraints = wf_payload.get("non_degenerate")
    if not isinstance(constraints, Mapping):
        return []
    parts: list[str] = []
    min_trades = constraints.get("min_trades")
    min_turnover = constraints.get("min_turnover")
    if min_trades is not None:
        try:
            parts.append(f"min_trades >= {int(min_trades)}")
        except (TypeError, ValueError):
            parts.append(f"min_trades >= {min_trades}")
    if min_turnover is not None:
        try:
            parts.append(f"min_turnover >= {float(min_turnover):.4f}")
        except (TypeError, ValueError):
            parts.append(f"min_turnover >= {min_turnover}")
    if not parts:
        return []
    excluded = wf_payload.get("non_degenerate_excluded")
    suffix = (
        f" (excluded {int(excluded)} candidate(s) during selection)"
        if excluded is not None
        else ""
    )
    return [
        "## Selection Constraints",
        "",
        f"- Non-degenerate: {', '.join(parts)}{suffix}",
        "",
    ]


def _integrity_reasons(payload: Mapping[str, object]) -> list[str]:
    reasons: list[str] = []
    if not payload:
        return reasons
    if "reasons" in payload:
        raw = payload.get("reasons") or []
        if isinstance(raw, list):
            reasons.extend(str(item) for item in raw if item)
    checks = payload.get("checks")
    if isinstance(checks, list):
        for check in checks:
            if not isinstance(check, Mapping):
                continue
            if check.get("ok", True):
                continue
            phase = check.get("phase") or "run"
            fold = check.get("fold")
            prefix = f"{phase}"
            if fold is not None:
                prefix = f"{phase} fold {fold}"
            for reason in check.get("reasons") or []:
                reasons.append(f"{prefix}: {reason}")
    return reasons


def _draws(path: Path) -> list[float]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list) or any(
        type(x) not in (float, int) or not math.isfinite(x) for x in data
    ):
        raise ValueError("Expected a single account's numeric Sharpe draws.")
    return [float(x) for x in data]


def _format_pct(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value * 100:.2f}%"


def _cash(amount: float, *, show_gain: bool = False) -> str:
    sign = "−" if amount < 0 else "+" if show_gain and amount else ""
    return f"{sign}${abs(amount):,.2f}"


def _format_currency(value: float | None) -> str:
    if value is None:
        return "n/a"
    return _cash(value)


def _render_exposures(exposures_path: Path | None, top_n: int) -> str:
    if exposures_path is None or not exposures_path.exists():
        return "_Exposures unavailable._"
    df = pd.read_csv(exposures_path)
    if df.empty or "weight" not in df.columns:
        return "_Exposures unavailable._"
    df = df.assign(abs_weight=df["weight"].abs())
    df = df.sort_values("abs_weight", ascending=False).head(top_n)
    lines = ["| Symbol | Qty | Market Value | Weight |", "| --- | ---:| ---:| ---:|"]
    for row in df.itertuples(index=False):
        weight = float(getattr(row, "weight"))
        lines.append(
            f"| {getattr(row, 'symbol')} | {getattr(row, 'qty'):.0f} | "
            f"{_cash(getattr(row, 'market_value'))} | {weight * 100:.2f}% |"
        )
    return "\n".join(lines)


def _daily_activity(
    folder: Path, config: Mapping, metrics: Mapping[str, object]
) -> list[str]:
    """Explain the difference between holding positions and placing orders."""
    integrity = _load_json(folder / "integrity.json")
    if integrity.get("ok") is not True:
        raise ValueError("Account failed the integrity check.")
    ledger = pd.read_csv(folder / "equity_curve.csv")
    stamps = ledger["timestamp"].astype("int64")
    if ledger.empty or not stamps.is_unique or not stamps.is_monotonic_increasing:
        raise ValueError("Single account needs ordered marks.")
    begin, end = pd.to_datetime([stamps.iloc[0], stamps.iloc[-1]], unit="ns")
    equity = ledger.equity.astype(float)
    opening = float(config["opening_cash"])
    if (
        not math.isfinite(opening)
        or opening <= 0
        or any(not math.isfinite(x) or x <= 0 for x in equity)
    ):
        raise ValueError("Invalid daily mark.")
    prior = equity.shift(1, fill_value=opening)
    if not all(
        math.isclose(r, expected, abs_tol=1e-12, rel_tol=1e-10)
        for r, expected in zip(ledger.returns, equity / prior - 1, strict=True)
    ):
        raise ValueError("Daily returns disagree with account marks.")
    fills = [
        json.loads(line)
        for line in (folder / "trades.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    tail = 0
    timestamps = [f["timestamp"] for f in fills]
    if (
        any(type(t) is not int for t in timestamps)
        or timestamps != sorted(timestamps)
        or not set(timestamps).issubset(set(stamps))
    ):
        raise ValueError("Fill clock outside the account ledger.")
    turnover = math.fsum(abs(f["price"] * f["qty"]) for f in fills)
    totals = {
        "total_turnover": turnover,
        "num_trades": len(fills),
        "traded_days": len(set(timestamps)),
        "commission_total": math.fsum(f["commission"] for f in fills),
        "slippage_total": math.fsum(abs(f["slippage"] * f["qty"]) for f in fills),
        "final_equity": equity.iloc[-1],
    }
    for key, value in totals.items():
        amount = _to_float(metrics.get(key))
        if (
            amount is None
            or not math.isfinite(amount)
            or not math.isclose(value, amount, abs_tol=1e-7, rel_tol=1e-12)
        ):
            raise ValueError(f"Account ledger disagrees with {key}.")
    lines = []
    if config.get("input_kind") == "synthetic":
        lines.extend(
            [
                "> **Synthetic example.** The prices and trading sessions are invented.",
                "",
            ]
        )
    if timestamps:
        last = pd.Timestamp(timestamps[-1], unit="ns")
        tail = int((stamps > timestamps[-1]).sum())
        lines.append(
            f"Across {len(stamps):,} observations there were {len(fills):,} fills on {len(set(timestamps)):,} dates. The last fill was on {last:%d %B %Y}."
        )
        if tail:
            lines[
                -1
            ] += f" The account kept marking its holdings for another {tail:,} observations."
    else:
        lines.append(f"No trades filled in {len(stamps):,} observations.")
    cap = config.get("turnover_caps", {}).get("turnover_cap")
    if cap is not None:
        lines.extend(
            [
                "",
                f"The limit of ${cap:,.2f} applies to the whole run. Buys and sells both use it. Fills used ${turnover:,.2f} at execution prices. "
                "A planned exit uses capacity too. Changing prices can move the final total beyond the estimate at order entry.",
            ]
        )
    final = equity.iloc[-1]
    lines.extend(
        [
            "",
            f"From {begin:%d %b %Y} to {end:%d %b %Y}, the account went from ${opening:,.2f} to ${final:,.2f} ({final/opening-1:+.2%}). "
            f"Leaving cash idle at zero interest would have kept ${opening:,.2f}. Both figures use the last mark, with no forced sale.",
            "",
        ]
    )
    if tail:
        last_balance = float(equity.loc[stamps == timestamps[-1]].iloc[0])
        lines.extend(
            [
                f"On the last day with a fill, the account closed at ${last_balance:,.2f}. The change from that close to the final mark was {_cash(final-last_balance,show_gain=True)}.",
                "",
            ]
        )
    borrow = _to_float(metrics.get("borrow_cost_total"))
    if borrow is not None and borrow > 0:
        paid = totals["commission_total"] + totals["slippage_total"] + borrow
        lines.extend(
            [
                "## What did it cost to hold the shorts?",
                "",
                (
                    f"Borrowing cost ${borrow:,.2f}, or {borrow/paid:.2%} of recorded costs."
                    if paid > 0
                    else f"Borrowing cost ${borrow:,.2f}."
                ),
                "",
                "| Borrow charge | Closing balance | Gain or loss |",
                "| --- | ---: | ---: |",
            ]
        )
        for rate, label in [(0, "None"), (0.5, "Half"), (1, "Recorded"), (2, "Double")]:
            balance = final + (1 - rate) * borrow
            lines.append(
                f"| {label} | ${balance:,.2f} | {_cash(balance-opening,show_gain=True)} |"
            )
        lines.extend(
            [
                "",
                "This changes only the dollars spent on borrowing. Every fill stays fixed and cash earns no interest. With different costs, a fresh run could choose different position sizes.",
                "",
            ]
        )
    if config.get("execution_mode") == "ioc" and not totals["slippage_total"] and fills:
        lines.extend(
            [
                "The simulated order price caps left no recorded slippage. A real market may fill less quantity or require a different price.",
                "",
            ]
        )
    return lines


def generate_summary(
    artifact_dir: str | Path,
    output_path: str | Path | None = None,
    *,
    title: str | None = None,
    top_exposures: int = 8,
    equity_image: str | Path | None = None,
    bootstrap_image: str | Path | None = None,
    factor_csv: str | Path | None = Path("data/factors/ff3_sample.csv"),
) -> Path:
    artifact_dir = Path(artifact_dir).resolve()
    if not artifact_dir.exists():
        raise FileNotFoundError(f"Artifact directory not found: {artifact_dir}")

    from .linked import linked_manifest

    if (artifact_dir / "equity_curve.csv").exists() and linked_manifest(
        artifact_dir
    ) is not None:
        raise ValueError("Use microalpha report for separately funded accounts.")
    metrics_path = artifact_dir / "metrics.json"
    bootstrap_path = artifact_dir / "bootstrap.json"
    exposures_path = artifact_dir / "exposures.csv"
    cost_path = artifact_dir / "cost_sensitivity.json"
    coverage_path = artifact_dir / "metadata_coverage.json"

    if not metrics_path.exists():
        raise FileNotFoundError(f"metrics.json not found under {artifact_dir}")

    metrics = _load_json(metrics_path)
    bootstrap_samples = _draws(bootstrap_path) if bootstrap_path.exists() else []
    if "bootstrap_nonpositive_share" in metrics:
        if not bootstrap_samples or _to_int(metrics.get("bootstrap_samples")) != len(
            bootstrap_samples
        ):
            raise ValueError("Wrong number of bootstrap draws.")
        share = sum(x <= 0 for x in bootstrap_samples) / len(bootstrap_samples)
        if _to_float(metrics["bootstrap_nonpositive_share"]) != share:
            raise ValueError("Recorded bootstrap share differs from the draws.")

    degenerate_reasons = _detect_degenerate_reasons(metrics, artifact_dir)

    output_path = (
        Path(output_path) if output_path is not None else artifact_dir / "summary.md"
    )

    lines: list[str] = []
    header = title or DEFAULT_TITLE
    lines.append(f"# {header}")
    lines.append("")

    manifest_payload = _load_manifest(artifact_dir)
    settings = (manifest_payload or {}).get("config_summary")
    single = isinstance(settings, Mapping) and settings.get("strict_daily") is True
    if single and isinstance(settings, Mapping):
        if title is None:
            lines[0] = "# One account from first mark to last"
        lines.extend(_daily_activity(artifact_dir, settings, metrics))
    lines.extend(_unsafe_banner(manifest_payload))
    lines.extend(_render_non_degenerate(manifest_payload))

    integrity_payload = _load_integrity(artifact_dir)
    integrity_reasons = (
        _integrity_reasons(integrity_payload) if integrity_payload else []
    )
    if integrity_payload and not bool(integrity_payload.get("ok", True)):
        lines.append("## Run marked invalid")
        lines.append("")
        lines.append("Integrity checks failed; results are not interpretable:")
        for reason in integrity_reasons or ["unspecified integrity failure"]:
            lines.append(f"- {reason}")
        lines.append("")

    lines.append("## Account statistics")
    lines.append("")
    lines.extend(_render_metric_table(metrics))
    lines.append("")
    from .daily_controls import daily_comparison

    comparison = daily_comparison(artifact_dir)
    if comparison:
        lines.extend(comparison.lines)
    else:
        lines.extend(_render_baselines_section(artifact_dir, output_path, metrics))

    if degenerate_reasons:
        lines.append("## Run is degenerate")
        lines.append("")
        lines.append("This run is not interpretable for performance claims:")
        for reason in degenerate_reasons:
            lines.append(f"- {reason}")
        lines.append("")

    exposure_section = _render_exposure_summary(metrics)
    if exposure_section:
        lines.append("## Exposure Summary")
        lines.append("")
        lines.append(exposure_section)
        lines.append("")

    lines.append("## Visuals")
    lines.append("")
    visuals_rendered = False
    if equity_image and Path(equity_image).exists():
        rel = _relpath(Path(equity_image), output_path)
        lines.append(f"![Equity Curve]({rel})")
        lines.append("")
        visuals_rendered = True
    if bootstrap_image and Path(bootstrap_image).exists():
        rel = _relpath(Path(bootstrap_image), output_path)
        lines.append(f"![Bootstrap Sharpe Histogram]({rel})")
        lines.append("")
        visuals_rendered = True
    if not visuals_rendered:
        lines.append("_No visuals available._")
        lines.append("")

    lines.extend(["## Resampling one account", ""])
    if bootstrap_samples:
        series = pd.Series(bootstrap_samples)
        count = int((series <= 0).sum())
        left, right = series.quantile([0.025, 0.975])
        lines.extend(
            [
                f"Of {len(series):,} resampled return paths, {count:,} ({count/len(series):.1%}) had a Sharpe ratio at or below zero. "
                f"The central 95% ranged from {left:.2f} to {right:.2f}.",
                "",
                "The resampling keeps the observed mean in the data. This fraction does not adjust for model selection.",
            ]
        )
    else:
        lines.append(
            "_No resampled paths are available. The current simulator skips resampling with fewer than three marks or no measurable return dispersion._"
        )
    lines.append("")

    lines.append("## Top Exposures")
    lines.append("")
    lines.append(
        _render_exposures(
            exposures_path if exposures_path.exists() else None, top_exposures
        )
    )
    lines.append("")

    factor_section = _render_factor_section(
        artifact_dir=artifact_dir,
        factor_csv=Path(factor_csv) if factor_csv and not single else None,
    )
    if factor_section:
        lines.append(factor_section)
        lines.append("")

    lines.append("## Cost & Metadata Robustness")
    lines.append("")
    costs = _load_json(cost_path) if cost_path.exists() else None
    if single:
        from .robustness import DEFAULT_MULTIPLIERS, compute_cost_sensitivity

        factors = (
            costs.get("multipliers") if costs is not None else list(DEFAULT_MULTIPLIERS)
        )
        if (
            not isinstance(factors, list)
            or not factors
            or not all(type(x) in (float, int) for x in factors)
        ):
            raise ValueError("Cost table requires numeric multipliers.")
        current = compute_cost_sensitivity(artifact_dir, multipliers=factors)
        if costs is not None and current != costs:
            raise ValueError(
                "Cost table differs from the ledger. Rebuild with microalpha report."
            )
        costs = current
    cost_section = _render_cost_section(costs)
    cost_breakdown = _render_cost_breakdown(costs)
    coverage_section = _render_coverage_section(coverage_path)
    if cost_section:
        lines.append(cost_section)
        lines.append("")
    if cost_breakdown:
        lines.append(cost_breakdown)
        lines.append("")
    if coverage_section:
        lines.append(coverage_section)
        lines.append("")
    if not cost_section and not cost_breakdown and not coverage_section:
        lines.append("_Robustness artifacts unavailable._")
        lines.append("")

    output_path = Path(output_path).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
    return output_path


def _parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact_dir", help="Path to an artifacts directory")
    parser.add_argument(
        "--output",
        default=None,
        help="Summary output path (default: summary.md inside the run)",
    )
    parser.add_argument("--title", default=None, help="Optional title override")
    parser.add_argument(
        "--top",
        type=int,
        default=8,
        help="Number of exposures to include in the table (default: 8)",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> None:
    args = _parse_args(argv)
    output_path = generate_summary(
        artifact_dir=args.artifact_dir,
        output_path=args.output,
        title=args.title,
        top_exposures=args.top,
        factor_csv=None,
    )
    print(f"Summary written to {output_path}")


__all__ = ["generate_summary", "main"]


def _render_metric_table(metrics: Mapping[str, object]) -> list[str]:
    entries = {
        "Annualized Sharpe": metrics.get("sharpe_ratio"),
        "MAR": metrics.get("calmar_ratio"),
        "MaxDD": metrics.get("max_drawdown"),
        "Turnover": metrics.get("total_turnover"),
    }
    lines = ["| Metric | Value |", "| --- | ---:|"]
    for label, value in entries.items():
        lines.append(f"| {label} | {_format_metric(label, value)} |")
    return lines


def _format_metric(label: str, value: object) -> str:
    if value is None:
        return "n/a"
    try:
        if not isinstance(value, (float, int, str)):
            return str(value)
        numeric = float(value)
    except (TypeError, ValueError):
        return str(value)
    if label == "MaxDD":
        return f"{numeric * 100:.2f}%"
    if label == "Turnover":
        return f"${numeric:,.2f}"
    return f"{numeric:.4f}"


def _render_exposure_summary(metrics: Mapping[str, object]) -> str | None:
    avg_net = metrics.get("avg_exposure")
    avg_gross = metrics.get("avg_gross_exposure")
    max_gross = metrics.get("max_gross_exposure")
    max_net = metrics.get("max_net_exposure")
    if all(val is None for val in (avg_net, avg_gross, max_gross, max_net)):
        return None
    lines = ["| Metric | Value |", "| --- | ---:|"]
    lines.append(f"| Avg net exposure | {_format_pct(_to_float(avg_net))} |")
    lines.append(f"| Avg gross exposure | {_format_pct(_to_float(avg_gross))} |")
    lines.append(f"| Max gross exposure | {_format_pct(_to_float(max_gross))} |")
    lines.append(f"| Max net exposure | {_format_pct(_to_float(max_net))} |")
    lines.append("")
    lines.append("_Exposure time series is recorded in equity_curve.csv._")
    return "\n".join(lines)


def _render_baselines_section(
    artifact_dir: Path, output_path: Path, metrics: Mapping[str, object]
) -> list[str]:
    lines: list[str] = ["## Baselines", ""]
    baselines = compute_baselines(artifact_dir)
    if baselines.empty:
        lines.append("_Baselines unavailable._")
        lines.append("")
        return lines

    status = load_baseline_status(artifact_dir) or {}
    hac_lags = _to_int(metrics.get("sharpe_hac_lags"))
    metrics_table = compute_baseline_metrics(
        baselines,
        flagship_metrics=metrics,
        hac_lags=hac_lags,
        status=status,
    )
    if not metrics_table.empty:
        lines.append(render_baseline_table(metrics_table))
        lines.append("")

    overlay_path = output_path.parent / f"{output_path.stem}_baselines.png"
    overlay = plot_baseline_overlay(baselines, overlay_path)
    if overlay:
        lines.append(f"![Baseline Overlay]({_relpath(overlay, output_path)})")
        lines.append("")

    baselines_csv = artifact_dir / "baselines.csv"
    if baselines_csv.exists():
        lines.append(f"- Baselines CSV: `{_relpath(baselines_csv, output_path)}`")

    missing_lines = _render_baseline_missing(status)
    if missing_lines:
        lines.extend(missing_lines)
    mom_entry = status.get("mom_12_1") if isinstance(status, Mapping) else None
    if isinstance(mom_entry, Mapping) and mom_entry.get("reason"):
        lines.append(f"- Momentum baseline: {mom_entry['reason']}")
    lines.append(
        "- Turnover for baselines is unit-notional weight turnover; flagship uses reported total_turnover."
    )
    lines.append("")
    return lines


def _render_baseline_missing(status: Mapping[str, object]) -> list[str]:
    lines: list[str] = []
    for key in ("eqw_universe", "market_proxy", "mom_12_1", "cash_rf"):
        entry = status.get(key) if isinstance(status, Mapping) else None
        if not isinstance(entry, Mapping):
            continue
        if entry.get("status") == "ok":
            continue
        reason = entry.get("reason") or "unavailable"
        label = BASELINE_LABELS.get(key, key)
        lines.append(f"- missing {label.lower()}: {reason}")
    return lines


def _render_cost_breakdown(payload: Mapping[str, object] | None) -> str | None:
    if payload is None:
        return None
    cost_basis = payload.get("cost_basis") if isinstance(payload, Mapping) else None
    if not isinstance(cost_basis, Mapping) or not cost_basis:
        return None
    commission = _to_float(cost_basis.get("commission_total"))
    slippage = _to_float(cost_basis.get("slippage_total"))
    borrow = _to_float(cost_basis.get("borrow_total"))
    total = _to_float(cost_basis.get("total"))
    lines = ["**Cost breakdown (totals)**", ""]
    lines.append("| Category | Total |")
    lines.append("| --- | ---:|")
    lines.append(f"| Commission | {_format_currency(commission)} |")
    lines.append(f"| Slippage | {_format_currency(slippage)} |")
    lines.append(f"| Borrow | {_format_currency(borrow)} |")
    lines.append(f"| Total | {_format_currency(total)} |")
    return "\n".join(lines)


def _to_float(value: object) -> float | None:
    if not isinstance(value, (int, float, str)):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _to_int(value: object) -> int | None:
    if not isinstance(value, (int, float, str)):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _resolve_trades_path(artifact_dir: Path) -> Path | None:
    for candidate in ("trades.jsonl", "trades.csv"):
        path = artifact_dir / candidate
        if path.exists():
            return path
    return None


def _count_trades(path: Path) -> int:
    if path.suffix.lower() == ".jsonl":
        with path.open("r", encoding="utf-8") as handle:
            return sum(1 for line in handle if line.strip())
    with path.open("r", encoding="utf-8") as handle:
        rows = 0
        header_seen = False
        for line in handle:
            if not line.strip():
                continue
            if not header_seen:
                header_seen = True
                continue
            rows += 1
        return rows


def _load_returns(artifact_dir: Path) -> pd.Series | None:
    equity_path = artifact_dir / "equity_curve.csv"
    if not equity_path.exists():
        return None
    df = pd.read_csv(equity_path)
    if df.empty:
        return pd.Series([], dtype=float)
    if "returns" in df.columns:
        return pd.Series(df["returns"], dtype=float).dropna()
    if "equity" not in df.columns:
        return None
    returns = pd.Series(df["equity"], dtype=float).pct_change().fillna(0.0)
    return returns


def _detect_degenerate_reasons(
    metrics: Mapping[str, object], artifact_dir: Path
) -> list[str]:
    reasons: list[str] = []
    num_trades = _to_float(metrics.get("num_trades"))
    if num_trades is None:
        trades_path = _resolve_trades_path(artifact_dir)
        if trades_path:
            num_trades = float(_count_trades(trades_path))
    if num_trades is not None and int(num_trades) == 0:
        reasons.append("num_trades == 0 (no executed trades)")

    turnover = _to_float(metrics.get("total_turnover"))
    if (
        turnover is not None
        and num_trades is not None
        and int(num_trades) == 0
        and turnover > 0
    ):
        reasons.append("turnover > 0 with zero trades (metrics inconsistent)")

    returns = _load_returns(artifact_dir)
    if returns is not None:
        returns = returns.dropna()
        if returns.empty:
            reasons.append("returns series is empty")
        else:
            variance = float(returns.var(ddof=0))
            if abs(variance) <= 1e-12:
                reasons.append(
                    "Return variance is at most 1e-12. Small variation can make ratios unstable."
                )

    return reasons


def _relpath(path: Path, output_path: Path) -> str:
    start = output_path.resolve().parent
    try:
        return os.path.relpath(path.resolve(), start)
    except ValueError:
        return str(path.resolve())


def _render_factor_section(
    *,
    artifact_dir: Path | str,
    factor_csv: Path | None,
    hac_lags: int = 5,
) -> str | None:
    if factor_csv is None or not factor_csv.exists():
        return None
    artifact_dir = Path(artifact_dir)
    equity_csv = artifact_dir / "equity_curve.csv"
    if not equity_csv.exists():
        return None

    from .factors import compute_factor_regression

    try:
        output = compute_factor_regression(
            equity_csv,
            factor_csv,
            hac_lags=hac_lags,
            allow_resample=True,
        )
    except Exception:  # pragma: no cover - fallback when regression fails
        return None
    if not output.results:
        return None

    lines = ["## Factor Regression (FF3 sample)", ""]
    lines.append("| Factor | Beta | t-stat |")
    lines.append("| --- | ---:| ---:|")
    for row in output.results:
        lines.append(f"| {row.name} | {row.beta:.4f} | {row.t_stat:.2f} |")
    lines.append("")
    meta = output.meta
    start = meta.overlap_start.date().isoformat() if meta.overlap_start else "n/a"
    end = meta.overlap_end.date().isoformat() if meta.overlap_end else "n/a"
    resample_note = ""
    if meta.resampled:
        rule = f", rule={meta.resample_rule}" if meta.resample_rule else ""
        resample_note = f" (resampled returns{rule})"
    lines.append(
        "_Frequency: "
        f"returns {meta.returns_freq}, factors {meta.factors_freq}; "
        f"overlap {start} to {end}; n_obs={meta.n_obs}{resample_note}._"
    )
    lines.append("")
    lines.append(
        "_Computed against `data/factors/ff3_sample.csv` using Newey-West standard errors._"
    )
    return "\n".join(lines)


def _render_cost_section(payload: Mapping[str, object] | None) -> str | None:
    if payload is None:
        return None
    grid = payload.get("grid") if isinstance(payload, Mapping) else None
    if not isinstance(grid, list) or not grid:
        return "_Cost sensitivity unavailable._"

    lines = [
        "**Cost sensitivity at fixed quantities**",
        "",
        "Each row scales the recorded commissions and slippage. The fills and borrowing charges stay fixed. The last column compares the annualized return with the original run.",
        "",
    ]
    lines.append("| Multiplier | Sharpe | MaxDD | CAGR | MAR | Cost drag (bps/yr) |")
    lines.append("| --- | ---:| ---:| ---:| ---:| ---:|")
    for row in grid:
        lines.append(
            "| "
            f"{float(row.get('multiplier', 0.0)):.2f} | "
            f"{float(row.get('sharpe_ratio', 0.0)):.5f} | "
            f"{_format_pct(row.get('max_drawdown'))} | "
            f"{_format_pct(row.get('cagr'))} | "
            f"{float(row.get('mar', 0.0)):.2f} | "
            f"{float(row.get('cost_drag_bps_per_year', 0.0)):.4f} |"
        )
    return "\n".join(lines)


def _render_coverage_section(coverage_path: Path) -> str | None:
    if not coverage_path.exists():
        return None
    payload = _load_json(coverage_path)
    coverage = payload.get("coverage") if isinstance(payload, Mapping) else None

    lines = ["**Metadata coverage (liquidity/borrow inputs)**", ""]
    if not isinstance(coverage, Mapping) or not coverage:
        lines.append("_Coverage unavailable._")
        note = payload.get("note")
        if note:
            lines.append("")
            lines.append(f"_{note}_")
        return "\n".join(lines)

    rows = [
        ("Notional with ADV", coverage.get("pct_notional_with_adv")),
        ("Notional with spread_bps", coverage.get("pct_notional_with_spread")),
        (
            "New short notional with a borrow rate",
            coverage.get("pct_short_notional_with_borrow_fee"),
        ),
    ]
    lines.append("| Metric | Value |")
    lines.append("| --- | ---:|")
    for label, value in rows:
        lines.append(f"| {label} | {_format_pct(value)} |")

    top = payload.get("fallback_top") or []
    if isinstance(top, list):
        top = [
            row
            for row in top
            if isinstance(row, Mapping)
            and any(
                row.get(k)
                for k in (
                    "missing_adv_trades",
                    "missing_spread_trades",
                    "missing_borrow_trades",
                )
            )
        ]
    if isinstance(top, list) and top:
        lines.append("")
        lines.append("Missing fields by symbol")
        for entry in top:
            lines.append(
                f"- {entry.get('symbol')}: "
                f"adv_missing={entry.get('missing_adv_trades', 0)}, "
                f"spread_missing={entry.get('missing_spread_trades', 0)}, "
                f"borrow_missing={entry.get('missing_borrow_trades', 0)}"
            )

    note = payload.get("note")
    if note:
        lines.append("")
        lines.append(f"_{note}_")
    return "\n".join(lines)
