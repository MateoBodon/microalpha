"""Render separate equity and bootstrap plots for Microalpha runs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np
import pandas as pd

from ..manifest import load_manifest

DEFAULT_TITLE = "Microalpha Flagship Performance"
DEFAULT_EQUITY_NAME = "equity_curve.png"
DEFAULT_BOOTSTRAP_NAME = "bootstrap_hist.png"


def _ensure_path(path: str | Path | None) -> Path | None:
    if path is None:
        return None
    candidate = Path(path)
    return candidate if candidate.exists() else None


def _load_bootstrap(path: Path | None) -> list[float]:
    if path is None:
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    if not isinstance(payload, list) or any(
        type(x) not in (int, float) for x in payload
    ):
        raise ValueError("Expected numeric draws for one account.")
    return [float(x) for x in payload]


def render_tearsheet(
    equity_csv: str | Path,
    bootstrap_json: str | Path | None,
    output_path: str | Path,
    *,
    bootstrap_output: str | Path | None = None,
    metrics_path: str | Path | None = None,
    title: str | None = None,
) -> Mapping[str, Path]:
    """Render equity and bootstrap plots.

    Parameters
    ----------
    equity_csv
        Equity curve CSV containing "timestamp" and "equity" columns.
    bootstrap_json
        JSON array of resampled Sharpe ratios from one account.
    output_path
        Either the target path for the equity plot or a directory in which the
        default filenames will be written.
    bootstrap_output
        Optional explicit path for the bootstrap histogram PNG. Defaults to
        ``<artifacts_dir>/bootstrap_hist.png``.
    metrics_path
        Optional metrics.json used to cross-check the final mark.
    title
        Optional title for the plots.
    """
    equity_df = pd.read_csv(equity_csv)
    if {"local_equity", "fold_id", "opening_cash"}.intersection(equity_df.columns):
        raise ValueError("Use microalpha report for separately funded accounts.")
    if "equity" not in equity_df.columns:
        raise ValueError("equity_curve.csv must include an 'equity' column.")

    ts = (
        pd.to_datetime(equity_df["timestamp"])
        if "timestamp" in equity_df.columns
        else pd.RangeIndex(len(equity_df))
    )
    equity = pd.Series(equity_df["equity"].to_numpy(dtype=float), index=ts)
    bootstrap_samples = _load_bootstrap(_ensure_path(bootstrap_json))

    base_path = Path(output_path)
    if base_path.suffix.lower() == ".png":
        equity_path = base_path
        artifacts_dir = equity_path.parent
    else:
        artifacts_dir = base_path
        equity_path = artifacts_dir / DEFAULT_EQUITY_NAME

    bootstrap_path = (
        Path(bootstrap_output)
        if bootstrap_output is not None
        else artifacts_dir / DEFAULT_BOOTSTRAP_NAME
    )

    artifacts_dir.mkdir(parents=True, exist_ok=True)
    equity_path.parent.mkdir(parents=True, exist_ok=True)
    bootstrap_path.parent.mkdir(parents=True, exist_ok=True)

    from .daily_controls import daily_comparison

    folder = Path(equity_csv).resolve().parent
    comparison = daily_comparison(folder)
    if (
        comparison
        and Path(equity_csv).resolve() != (folder / "equity_curve.csv").resolve()
    ):
        raise ValueError("The controls belong to the recorded account ledger.")
    meta = load_manifest(folder, required=False) or {}
    info = meta.get("config_summary", {})
    if meta.get("run_invalid", False) is not False or isinstance(
        meta.get("walkforward"), dict
    ):
        raise ValueError("Expected a complete single account.")
    synthetic = info.get("input_kind") == "synthetic"
    strict = info.get("strict_daily") is True
    series_label = "Synthetic account" if synthetic else "Single account"
    heading = title or series_label
    if title and synthetic:
        heading = f"{title}  ·  Synthetic account"
    if equity.empty or not bool(np.isfinite(equity).all()):
        raise ValueError("Need finite closing marks.")
    if metrics_path is not None:
        metrics = json.loads(Path(metrics_path).read_text(encoding="utf-8"))
        if "final_equity" in metrics and not np.isclose(
            metrics["final_equity"], equity.iloc[-1], atol=1e-7, rtol=1e-12
        ):
            raise ValueError("Final equity does not match the ledger.")
    # Font discovery belongs to plotting, even on a cold CLI start.
    from matplotlib.dates import AutoDateLocator, ConciseDateFormatter
    from matplotlib.figure import Figure
    from matplotlib.ticker import MaxNLocator, PercentFormatter, StrMethodFormatter

    opening = float(info.get("opening_cash", equity.iloc[0]))
    high = equity.cummax().clip(lower=opening)
    drawdown = equity / high - 1
    paper = "#fbfaf6"
    ink = "#102d40"
    teal = "#006c67"
    red = "#ab452e"
    muted = "#415e68"
    hair = "#d4deda"

    def style(axis):
        axis.set_facecolor(paper)
        axis.set_axisbelow(True)
        axis.grid(visible=True, axis="y", color=hair, linewidth=0.65)
        axis.tick_params(colors=muted, labelsize=9.5, pad=7, length=0)
        for side in axis.spines.values():
            side.set_visible(False)

    last = None
    if strict:
        events = (folder / "trades.jsonl").read_text(encoding="utf-8").splitlines()
        if events:
            last = pd.to_datetime(json.loads(events[-1])["timestamp"], unit="ns")
            if last not in equity.index:
                raise ValueError("Last fill outside the account calendar.")
    fig_equity = Figure(figsize=(9.6, 7.1 if comparison else 6.55), facecolor=paper)
    upper, lower = fig_equity.subplots(
        2, 1, sharex=True, gridspec_kw={"height_ratios": [1.7, 1]}
    )
    fig_equity.subplots_adjust(
        left=0.165,
        right=0.96,
        bottom=0.115,
        top=0.71 if comparison else 0.765,
        hspace=0.46,
    )
    for ax in (upper, lower):
        style(ax)
        ax.margins(x=0)
        if last is not None:
            ax.axvline(last, linestyle=(0, (3, 3)), color=muted, linewidth=1.15)
    fig_equity.text(0.046, 0.927, heading, fontsize=18, weight="bold", color=ink)
    desc = f"{len(equity):,} observations"
    if last is not None:
        after = int((equity.index > last).sum())
        desc += f"   /   The dashed line marks the last fill on {last:%d %B %Y}   /   {after:,} later marks"
    fig_equity.text(0.046, 0.873, desc, fontsize=11, color=muted)
    upper.set_title(
        "Account balance", fontsize=11.5, color=ink, loc="left", weight="bold", pad=10
    )
    upper.set_title(
        f"Last mark   ${equity.iloc[-1]:,.2f}",
        fontsize=11,
        color=teal,
        loc="right",
        pad=10,
    )
    cash = upper.axhline(opening, color=muted, alpha=0.8, linewidth=1.1)
    if comparison:
        (basket,) = upper.plot(
            equity.index, comparison.basket, color="#99511d", ls="-.", lw=1.25
        )
    (net,) = upper.plot(equity.index, equity.values, color=teal, lw=1.45)
    if comparison:
        fig_equity.legend(
            [net, basket, cash],
            ["Account after costs", "Equal dollars before costs", "Idle cash"],
            loc="upper left",
            bbox_to_anchor=(0.035, 0.852),
            ncol=3,
            frameon=False,
            labelcolor=ink,
            handlelength=3.0,
            fontsize=10.5,
        )
    upper.yaxis.set_major_locator(MaxNLocator(nbins=5, min_n_ticks=3))
    upper.yaxis.set_major_formatter(
        StrMethodFormatter("${x:,.2f}" if np.ptp(equity.values) < 10 else "${x:,.0f}")
    )
    lower.set_title(
        "Account decline from the previous high",
        fontsize=11.5,
        color=ink,
        loc="left",
        weight="bold",
        pad=12,
    )
    lower.set_title(
        f"Worst   {drawdown.min():.2%}", fontsize=11, color=red, loc="right", pad=12
    )
    lower.fill_between(equity.index, drawdown.to_numpy(), 0, color=red, alpha=0.17)
    lower.plot(equity.index, drawdown.to_numpy(), color=red, lw=1.15)
    lower.yaxis.set_major_locator(MaxNLocator(nbins=4))
    lower.yaxis.set_major_formatter(
        PercentFormatter(xmax=1, decimals=1 if drawdown.min() > -0.04 else 0)
    )
    if isinstance(equity.index, pd.DatetimeIndex):
        locator = AutoDateLocator(minticks=3, maxticks=7)
        lower.xaxis.set_major_locator(locator)
        lower.xaxis.set_major_formatter(ConciseDateFormatter(locator))
    fig_equity.savefig(equity_path, dpi=160)

    fig_hist = Figure(figsize=(9.6, 4.8), facecolor=paper)
    ax_hist = fig_hist.subplots()
    fig_hist.subplots_adjust(left=0.1, right=0.94, bottom=0.17, top=0.714)
    style(ax_hist)
    fig_hist.text(
        0.046,
        0.892,
        f"{series_label}   /   Resampled Sharpe ratios",
        fontsize=17,
        color=ink,
        weight="bold",
    )
    if bootstrap_samples:
        x: np.ndarray = np.asarray(bootstrap_samples, dtype=float)
        if not np.isfinite(x).all():
            raise ValueError("Expected finite Sharpe ratios.")
        hits = int((x <= 0).sum())
        caption = (
            f"{hits:,} of {len(x):,} draws ({hits/len(x):.1%}) were at or below zero."
        )
        fig_hist.text(0.046, 0.807, caption, fontsize=11.5, color=muted)
        ax_hist.hist(x, bins=min(50, max(10, len(x) // 20)), color=teal, rwidth=0.86)
        ax_hist.set_xlabel("Annualized Sharpe ratio", labelpad=7, color=muted)
        ax_hist.set_ylabel("Number of draws", labelpad=10, color=muted)
        ax_hist.yaxis.set_major_locator(MaxNLocator(nbins=5, integer=True))
        ax_hist.axvline(0, color=red, lw=1.6)
    else:
        ax_hist.set_axis_off()
        ax_hist.text(
            0.5, 0.5, "No return paths were resampled.", ha="center", va="center"
        )
    fig_hist.savefig(bootstrap_path, dpi=160)
    return {
        "equity_curve": equity_path.resolve(),
        "bootstrap_hist": bootstrap_path.resolve(),
    }


def _parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("equity_csv", help="Path to equity_curve.csv")
    parser.add_argument("--bootstrap", help="Path to bootstrap.json")
    parser.add_argument("--metrics", help="Path to metrics.json")
    parser.add_argument("--output", required=True, help="Output PNG file path")
    parser.add_argument(
        "--bootstrap-output",
        default=None,
        help="Optional override for bootstrap histogram PNG path",
    )
    parser.add_argument("--title", default=None, help="Optional custom title")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> None:
    args = _parse_args(argv)
    outputs = render_tearsheet(
        equity_csv=args.equity_csv,
        bootstrap_json=args.bootstrap,
        output_path=args.output,
        bootstrap_output=args.bootstrap_output,
        metrics_path=args.metrics,
        title=args.title,
    )
    print(
        "\n".join(
            [
                f"Equity curve plot written to {outputs['equity_curve']}",
                f"Bootstrap histogram written to {outputs['bootstrap_hist']}",
            ]
        )
    )


__all__ = [
    "render_tearsheet",
    "main",
    "DEFAULT_EQUITY_NAME",
    "DEFAULT_BOOTSTRAP_NAME",
]
