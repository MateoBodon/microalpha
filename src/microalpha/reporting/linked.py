"""Report independently funded walk-forward test folds on a common index."""

from __future__ import annotations

import csv
import json
import math
import os
import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import quote

import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator, PercentFormatter, ScalarFormatter

from ..fold_index import BASIS
from ..manifest import load_manifest

_LOCAL = {"local_equity", "fold_id", "opening_cash"}


@dataclass(frozen=True)
class Fold:
    number: int
    start: int
    end: int
    opening: float
    close: float
    fills: int
    commission: float
    notional: float
    slippage: float


def _expect(ok: Any, reason: str) -> None:
    if not ok:
        raise ValueError(f"Linked report: {reason}")


def linked_manifest(root: Path) -> dict[str, Any] | None:
    """Do not fall through to the dollar report if a linked manifest is lost."""
    with (root / "equity_curve.csv").open(encoding="utf-8-sig", newline="") as stream:
        marked = _LOCAL.intersection(next(csv.reader(stream), []))
    manifest = load_manifest(root, required=False) or {}
    _expect(
        manifest.get("run_invalid", False) is False,
        "run is incomplete or marked invalid",
    )
    details = manifest.get("walkforward")
    basis = details.get("aggregate_basis") if isinstance(details, dict) else None
    if basis == BASIS:
        return manifest
    _expect(
        not isinstance(details, dict),
        "historical walk-forward report requires separate review",
    )
    _expect(not marked and not basis, "missing or unsupported walk-forward basis")
    return None


def _fills(
    root: Path, ledger: pd.DataFrame
) -> dict[int, list[tuple[float, float, float]]]:
    """Use exact event times. Raw fill dollars belong to one local account."""
    owners = dict(zip(ledger.timestamp, ledger.fold_id))
    out: dict[int, list[tuple[float, float, float]]] = {}
    with (root / "trades.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            if not line.strip():
                continue
            fill = json.loads(line)
            ts = fill["timestamp"]
            _expect(type(ts) is int and ts in owners, "unmatched fill timestamp")
            owner = owners[ts]
            _expect(fill.get("fold_id", owner) == owner, "wrong fill fold")
            fee = float(fill["commission"])
            amount = abs(float(fill["price"]) * float(fill["qty"]))
            slip = abs(float(fill.get("slippage", 0)) * float(fill["qty"]))
            _expect(
                all(math.isfinite(x) for x in (fee, amount, slip)) and amount > 0,
                "invalid fill",
            )
            out.setdefault(owner, []).append((fee, amount, slip))
    return out


def _same(actual: Any, expected: Any, field: str) -> None:
    _expect(
        np.allclose(actual, expected, rtol=1e-10, atol=1e-12),
        f"inconsistent {field}",
    )


def _read(root: Path) -> tuple[pd.DataFrame, list[Fold], int, np.ndarray]:
    df = pd.read_csv(root / "equity_curve.csv")
    required = _LOCAL | {"timestamp", "equity", "returns", "exposure", "gross_exposure"}
    _expect(len(df) and required <= set(df), "incomplete equity ledger")
    _expect(
        pd.api.types.is_integer_dtype(df.timestamp)
        and pd.api.types.is_integer_dtype(df.fold_id)
        and df.timestamp.is_monotonic_increasing
        and df.timestamp.is_unique,
        "require ordered, unique integer nanoseconds and integer fold IDs",
    )
    df["date"] = pd.to_datetime(df.timestamp, unit="ns")
    _expect(df.date.notna().all(), "invalid dates")
    _expect(np.isfinite(df[sorted(required)].to_numpy(float)).all(), "nonfinite ledger")
    _expect(
        (df[["local_equity", "opening_cash", "equity"]] > 0).all().all(),
        "nonpositive account or index level",
    )
    _expect(
        (df.gross_exposure + 1e-12 >= df.exposure.abs()).all(),
        "gross below absolute net exposure",
    )
    _same(df.opening_cash, df.opening_cash.iloc[0], "fixed opening cash")
    fills = _fills(root, df)
    records = json.loads((root / "folds.json").read_text(encoding="utf-8"))
    links = [f for f in records if f.get("link") is not None]
    ids = [f["fold_id"] for f in links]
    _expect(
        ids
        and ids == sorted(set(ids)) == df.fold_id.drop_duplicates().tolist()
        and df.fold_id.is_monotonic_increasing,
        "fold order or coverage",
    )
    start_level = float(links[0]["link"]["linked_opening"])
    _expect(math.isfinite(start_level) and start_level > 0, "invalid opening index")
    _same(start_level, df.opening_cash.iloc[0], "first opening balance")
    current = start_level
    folds = []
    for record, (_, part) in zip(links, df.groupby("fold_id", sort=False), strict=True):
        number = int(part.fold_id.iloc[0])
        link = record["link"]
        opening = float(part.opening_cash.iloc[0])
        local = part.local_equity.to_numpy(float)
        trades = fills.get(number, [])
        _expect(
            (
                link["first_timestamp"],
                link["last_timestamp"],
                link["observations"],
                link["trades"],
            )
            == (
                part.timestamp.iloc[0],
                part.timestamp.iloc[-1],
                len(part),
                len(trades),
            ),
            f"fold {number} dates, observation count or fills",
        )
        _same(
            [link["opening_cash"], link["local_close"], link["linked_opening"]],
            [opening, local[-1], current],
            f"fold {number} endpoints",
        )
        _same(part.returns, local / np.r_[opening, local[:-1]] - 1, "local returns")
        _same(part.equity, current * (local / opening), "linked equity")
        current = float(part.equity.iloc[-1])
        _same(link["linked_close"], current, "linked close")
        folds.append(
            Fold(
                int(number),
                int(part.index[0]),
                int(part.index[-1]),
                opening,
                float(local[-1]),
                len(trades),
                math.fsum(t[0] for t in trades),
                math.fsum(t[1] for t in trades),
                math.fsum(t[2] for t in trades),
            )
        )
    index = np.r_[100.0, df.equity.to_numpy(float) / start_level * 100]
    if (root / "metrics.json").is_file():
        metrics = json.loads((root / "metrics.json").read_text(encoding="utf-8"))
        for key, value in (
            ("commission_total", math.fsum(f.commission for f in folds)),
            ("total_turnover", math.fsum(f.notional for f in folds)),
            ("slippage_total", math.fsum(f.slippage for f in folds)),
            ("num_trades", sum(f.fills for f in folds)),
        ):
            if key in metrics:
                _same(metrics[key], value, key)
    return df, folds, len(records) - len(links), index


def _financing(root: Path, folds: list[Fold], strict: bool) -> float | None:
    """Reconcile each test account separately. A holdout has its own book."""
    integrity = root / "integrity.json"
    if not integrity.exists():
        _expect(not strict, "missing integrity receipt")
        return None
    check = json.loads(integrity.read_text(encoding="utf-8"))
    _expect(check.get("ok") is True, "failed integrity checks")
    records = [r for r in check.get("checks", []) if r.get("phase") == "test"]
    if not records and not strict:
        return None
    _expect(
        [r["fold"] for r in records] == [f.number for f in folds], "integrity coverage"
    )
    charges = []
    for row, fold in zip(records, folds):
        _expect(row["ok"] is True, "invalid test account")
        values = row["details"]
        for field, value in (
            ("commission_total", fold.commission),
            ("slippage_total", fold.slippage),
            ("turnover", fold.notional),
            ("num_trades", fold.fills),
        ):
            _same(values[field], value, field)
        charge = float(values["borrow_cost_total"])
        _expect(math.isfinite(charge) and charge >= 0, "invalid borrow_cost_total")
        charges.append(charge)
    borrow = math.fsum(charges)
    metrics = json.loads((root / "metrics.json").read_text(encoding="utf-8"))
    _same(metrics["borrow_cost_total"], borrow, "borrow_cost_total")
    if strict:
        _expect(metrics.get("aggregate_basis") == BASIS, "incorrect metrics basis")
        _same(metrics["observations"], folds[-1].end + 1, "observations")
        _same(metrics["num_trades"], sum(f.fills for f in folds), "num_trades")
    return borrow


def _chart(
    output: Path,
    title: str,
    dates: pd.Series,
    folds: list[Fold],
    index: np.ndarray,
    dd: np.ndarray,
    unsafe: bool,
    synthetic: bool,
) -> None:
    ink, blue, red, muted = "#152e3b", "#006d70", "#a43824", "#4c606b"
    fig = Figure(figsize=(10, 6.4), facecolor="#fcfcf9")
    fig.text(
        0.075,
        0.943,
        ("SYNTHETIC EXAMPLE" if synthetic else "WALK-FORWARD")
        + "     /     SEPARATELY FUNDED TESTS",
        size=9,
        weight="bold",
        color=blue,
    )
    fig.text(
        0.075,
        0.881,
        textwrap.shorten(title, width=45, placeholder="…"),
        size=19,
        weight="bold",
        color=ink,
        parse_math=False,
    )
    subtitle = (
        f"Test folds  {len(folds)}    /    Observations  {len(dates):,}    /    "
        f"Return {index[-1] / 100 - 1:+.2%}    /    Worst decline {dd.min():.2%}"
    )
    fig.text(0.075, 0.827, subtitle, size=11, color=ink)
    top = fig.add_axes((0.095, 0.46, 0.855, 0.29))
    bottom = fig.add_axes((0.095, 0.18, 0.855, 0.17), sharex=top)
    x = np.arange(len(index))
    for ax in (top, bottom):
        ax.set_facecolor("none")
        ax.spines[:].set_visible(False)
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#dbe1e0", linewidth=0.75)
        ax.tick_params(length=0, pad=7, colors=muted, labelsize=9)
        ax.set_xlim(-0.015 * x[-1], x[-1] * 1.015)
        for fold in folds[1:]:
            ax.axvline(
                fold.start + 0.5,
                color="#8b9ca1",
                linestyle="--",
                linewidth=0.9,
                alpha=min(1.0, 24 / len(folds)),
            )
    top.set_title(
        "Linked wealth   /   100 at the first open",
        loc="left",
        color=ink,
        fontsize=11,
        weight="bold",
        pad=10,
    )
    top.yaxis.set_major_locator(MaxNLocator(4))
    top.yaxis.set_major_formatter(ScalarFormatter(useOffset=False))
    top.tick_params(labelbottom=False)
    top.axhline(100, color=muted, linewidth=0.9)
    top.plot(x, index, color=blue, linewidth=2.1)
    top.scatter([0, x[-1]], [100, index[-1]], color=blue, s=27, zorder=3)
    bottom.set_title(
        "Decline from the running peak",
        loc="left",
        color=ink,
        fontsize=11,
        weight="bold",
        pad=10,
    )
    bottom.set_ylim(min(-0.01, dd.min() * 1.12), 0.0)
    bottom.yaxis.set_major_locator(MaxNLocator(3))
    bottom.yaxis.set_major_formatter(PercentFormatter(1))
    bottom.fill_between(x, dd, 0, color="#f4ddd5")
    bottom.plot(x, dd, color=red, linewidth=1.7)
    ticks = np.unique(np.rint(np.linspace(0, x[-1], min(7, len(index)))).astype(int))
    bottom.set_xticks(
        ticks,
        ["Open" if i == 0 else dates.iloc[i - 1].strftime("%d %b %Y") for i in ticks],
    )
    caption = "Dashed lines mark account resets. " if len(folds) > 1 else ""
    caption += "The index compounds test returns in observation order."
    fig.text(0.075, 0.08, caption, size=9.7, color=muted)
    note = "No closing trades are assumed at fold ends."
    if unsafe:
        note = "Unsafe execution settings. Diagnostic use only."
    fig.text(0.075, 0.043, note, size=9.7, color=red if unsafe else muted)
    fig.savefig(output, dpi=145)


def render_linked(
    root: Path,
    manifest: dict[str, Any],
    *,
    summary: Path,
    image: Path,
    title: str | None = None,
) -> dict[str, str]:
    """Summarize recorded test returns without constructing a pooled test."""
    _expect(not manifest.get("run_invalid"), "run marked invalid")
    info = manifest["walkforward"]
    strict = info.get("strict_daily") is True
    synthetic = info.get("input_kind") == "synthetic"
    frame, folds, skipped, index = _read(root)
    borrow = _financing(root, folds, strict)
    dd = index / np.maximum.accumulate(index) - 1
    title = " ".join((title or "Linked wealth and drawdown").split())
    unsafe = bool(manifest.get("unsafe_execution"))
    summary = summary.resolve()
    if image.suffix.lower() != ".png":
        image = image / "linked_wealth.png"
    image = image.resolve()
    _expect(summary.suffix.lower() in {".md", ".markdown"}, "choose a Markdown output")
    target = quote(Path(os.path.relpath(image, summary.parent)).as_posix(), safe="/")
    lines = [f"# {title}", ""]
    if synthetic:
        lines += [
            "> **Synthetic example.** These simulated returns describe a software test with invented prices.",
            "",
        ]
    if strict:
        tests = json.loads((root / "folds.json").read_text(encoding="utf-8"))
        dates = [
            (pd.Timestamp(r["snapshot_date"]), pd.Timestamp(r["decision_at"]))
            for fold in tests
            for r in (fold.get("filter_diagnostics") or {}).get("per_rebalance", [])
            if r.get("snapshot_date")
        ]
        if dates:
            latest = max(s for s, _ in dates)
            used = [d for s, d in dates if s == latest]
            if len(used) > 1:
                lines += [
                    f"The strategy used the {latest:%d %B %Y} membership list for {len(used)} "
                    f"of {len(dates)} dated test decisions. It last used that list on {max(used):%d %B %Y}.",
                    "",
                ]
    if unsafe:
        lines += [
            "> **Unsafe execution settings.** Use this run for diagnostics only.",
            "",
        ]
    trough = int(dd.argmin())
    meaning = "The index never fell below a prior peak."
    if trough:
        peak = int(np.argmax(index[:trough]))
        when = (
            "the opening balance"
            if not peak
            else f"the peak on {frame.date.iloc[peak - 1]:%Y-%m-%d}"
        )
        meaning = (
            f"The largest decline was **{abs(float(dd[trough])):.2%}**, "
            f"from {index[peak]:,.2f} at {when} to {index[trough]:,.2f} "
            f"on {frame.date.iloc[trough - 1]:%Y-%m-%d}."
        )
    lines += [
        f"Test returns took the index from 100 to **{index[-1]:,.2f}** "
        f"({index[-1] / 100 - 1:+.2%}). {meaning}",
        "",
        f"![Linked wealth and drawdown over {len(frame)} test observations]({target})",
        "",
        "## What restarts",
        "",
        f"Each test fold starts flat with ${folds[0].opening:,.2f}. "
        "Its first return compares the first marked balance with that opening cash. "
        "Later returns compare successive local balances. The index compounds only "
        "these test returns. Each fold ends at its last mark. Positions can remain "
        "open there. No positions carry over and no closing trades or transition "
        "costs are added.",
        "",
    ]
    if len(folds) > 1:
        nxt = folds[1]
        i = nxt.start
        lines += [
            f"At the start of fold {nxt.number}, the local account moved from "
            f"${nxt.opening:,.2f} to ${frame.local_equity.iloc[i]:,.2f} "
            f"({frame.returns.iloc[i]:+.2%}). The index moved from {index[i]:,.2f} "
            f"to {index[i + 1]:,.2f}. The prior account closed at ${folds[0].close:,.2f}.",
            "",
        ]
    lines += [
        "## Test folds",
        "",
        "| ID | First mark | Last mark | Return | Index close |",
        "| ---: | --- | --- | ---: | ---: |",
    ]
    for fold in folds:
        lines.append(
            f"| {fold.number} | {frame.date.iloc[fold.start]:%Y-%m-%d} | "
            f"{frame.date.iloc[fold.end]:%Y-%m-%d} | {fold.close / fold.opening - 1:+.2%} | "
            f"{index[fold.end + 1]:,.2f} |"
        )
    if skipped:
        lines += [
            "",
            f"This table excludes {skipped} scheduled folds without a linked test path.",
        ]
    lines += [
        "",
        "## Local accounts",
        "",
        "| ID | Close | Fills | Traded value | Commissions |",
        "| ---: | ---: | ---: | ---: | ---: |",
    ]
    for fold in folds:
        lines.append(
            f"| {fold.number} | ${fold.close:,.2f} | {fold.fills:,} | "
            f"${fold.notional:,.2f} | ${fold.commission:,.2f} |"
        )
    lines += [
        "",
        f"The test accounts recorded ${sum(f.notional for f in folds):,.2f} in traded "
        f"notional and ${sum(f.commission for f in folds):,.2f} in commissions. "
        "These figures add the local accounts in dollars.",
    ]
    if borrow is not None:
        lines += [
            "",
            f"The accounts paid ${borrow:,.2f} in borrowing charges. "
            f"Absolute slippage across the fills totaled ${math.fsum(f.slippage for f in folds):,.2f}. "
            "Both already enter the reported returns.",
        ]
    if strict:
        lines.extend(
            [
                "",
                "Each session charges carried shorts at that day's close using the annual rate divided by 252.",
            ]
        )
        if info.get("execution_mode") == "ioc":
            lines.append(
                "In this immediate-or-cancel model, the fill price on a market order is capped at the observed close. Partial fills can still change holdings."
            )
        elif info.get("execution_mode") == "market":
            lines.append(
                "The market-order model applies its configured price impact without the immediate-or-cancel price cap."
            )
    lines += [
        "",
        f"Across {len(frame):,} test observations, average local net exposure was "
        f"{frame.exposure.mean():.2%} and average gross exposure was "
        f"{frame.gross_exposure.mean():.2%}.",
        "",
        "The chart spaces test observations equally. It excludes training windows "
        "and any separate holdout. The fold selection tests apply only to training data.",
    ]
    summary.parent.mkdir(parents=True, exist_ok=True)
    image.parent.mkdir(parents=True, exist_ok=True)
    _chart(image, title, frame.date, folds, index, dd, unsafe, synthetic)
    summary.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {
        "artifact_dir": str(root),
        "aggregate_basis": BASIS,
        "summary_path": str(summary),
        "equity_curve_path": str(image),
    }
