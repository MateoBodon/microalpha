"""Two calendar-matched references for the strict single-account example."""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

import pandas as pd

from microalpha.manifest import load_manifest
from microalpha.metrics import compute_metrics

FILENAME = "daily_controls.json"


def save_controls(
    folder: Path,
    frames: Mapping[str, pd.DataFrame | None],
    snapshots: Mapping[pd.Timestamp, pd.DataFrame],
    opening: float,
    panel: str,
) -> str:
    """Decide after the first close with an older snapshot. Enter one close later."""
    reference = next(iter(frames.values()))
    if reference is None or reference.empty:
        raise ValueError("A control requires a price calendar.")
    dates = pd.DatetimeIndex(reference.index)
    if not dates.is_unique or not dates.is_monotonic_increasing:
        raise ValueError("Control dates must be unique and ordered.")

    first = min(snapshots, default=None)
    if first is None:
        raise ValueError("No dated membership for a passive comparison.")
    decision = int(dates.searchsorted(first, side="right"))
    entry = decision + 1
    if entry >= len(dates):
        raise ValueError(
            "A passive comparison needs a prior snapshot and a later entry close."
        )
    cutoff = max(d for d in snapshots if d < dates[decision])
    names = snapshots[cutoff].index
    if names.empty or not names.is_unique or not set(names) <= set(frames):
        raise ValueError(
            "The first eligible basket must fit inside the declared panel."
        )

    # Fixed shares, no rebalancing. Save derived levels, never source quotes.
    legs = []
    for symbol in sorted(names):
        frame = frames[symbol]
        if frame is None or not dates.equals(frame.index):
            raise ValueError("The comparison requires every close on the same dates.")
        prices = frame["close"].iloc[entry:].astype(float)
        if not all(0 < p < math.inf for p in prices):
            raise ValueError("Comparison prices must be finite and positive.")
        legs.append((prices / prices.iloc[0]).tolist())
    levels = [opening] * entry + [
        opening * (math.fsum(values) / len(legs)) for values in zip(*legs, strict=True)
    ]
    if not all(0 < value < math.inf for value in levels):
        raise ValueError("Comparison marks exceed the supported range.")
    data = {
        "panel_sha256": panel,
        "opening": opening,
        "members": len(legs),
        "snapshot": cutoff.date().isoformat(),
        "decision": dates[decision].date().isoformat(),
        "entry": dates[entry].date().isoformat(),
        "dates": dates.strftime("%Y-%m-%d").tolist(),
        "cash": [opening] * len(dates),
        "basket": levels,
    }
    raw = (json.dumps(data, indent=2, allow_nan=False) + "\n").encode()
    (folder / FILENAME).write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class Comparison:
    lines: list[str]
    basket: tuple[float, ...]


def daily_comparison(folder: Path) -> Comparison | None:
    """Use the run's saved controls even if the report is built elsewhere."""
    manifest = load_manifest(folder, required=False) or {}
    config = manifest.get("config_summary", {})
    path = folder / FILENAME
    if config.get("strict_daily") is not True:
        if path.exists() or "controls_sha256" in config:
            raise ValueError("Daily controls require a strict account manifest.")
        return None
    if not path.is_file():
        raise ValueError("Missing daily controls. Run the strict example again.")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != config.get("controls_sha256"):
        raise ValueError("Daily control digest differs from the run manifest.")
    data = json.loads(raw)
    opening = float(config["opening_cash"])
    ledger = pd.read_csv(folder / "equity_curve.csv", converters={"equity": float})
    times = ledger["timestamp"]
    days = pd.DatetimeIndex(pd.to_datetime(data["dates"], format="%Y-%m-%d"))
    if (
        not 0 < opening < math.inf
        or data["panel_sha256"] != config["panel_sha256"]
        or data["opening"] != opening
        or times.dtype.kind not in "iu"
        or times.tolist() != [day.value for day in days]
        or data["cash"] != [opening] * len(days)
    ):
        raise ValueError(
            "Daily controls and the account must share dates, inputs and opening cash."
        )
    snapshot = pd.Timestamp(data["snapshot"])
    decision, entry = days.get_indexer(
        pd.DatetimeIndex([data["decision"], data["entry"]])
    )
    if (
        decision < 0
        or entry != decision + 1
        or not snapshot < days[decision]
        or (decision > 0 and snapshot < days[decision - 1])
        or type(data["members"]) is not int
        or data["members"] < 1
        or data["basket"][: entry + 1] != [opening] * (entry + 1)
    ):
        raise ValueError("Unexpected basket membership, timing or opening.")
    rows: list[str] = []
    metrics = json.loads((folder / "metrics.json").read_bytes())
    for label, values, traded in [
        ("Account after costs", ledger["equity"].tolist(), metrics["total_turnover"]),
        ("Idle cash", data["cash"], 0.0),
        ("Equal dollars, before costs", data["basket"], opening),
    ]:
        marks = [
            {"timestamp": t, "equity": value}
            for t, value in zip(times, values, strict=True)
        ]
        stats = compute_metrics(marks, 0.0, initial_equity=opening)
        if not rows:
            for key in (
                "sharpe_ratio",
                "calmar_ratio",
                "max_drawdown",
                "cagr",
                "final_equity",
            ):
                if not math.isclose(
                    stats[key], metrics[key], rel_tol=1e-10, abs_tol=1e-12
                ):
                    raise ValueError(f"Account and comparison disagree on {key}.")
        final = stats["final_equity"]
        rows.append(
            f"| {label} | {final:,.2f} | {final/opening - 1:+.2%} | "
            f"{stats['cagr']:+.2%} | {stats['sharpe_ratio']:.4f} | {stats['calmar_ratio']:.4f} | "
            f"{stats['max_drawdown']:.2%} | {traded:,.2f} |"
        )
    lines = [
        "## Same dates, three ways to hold the money",
        "",
        f"All three start with ${opening:,.2f} and cover the same {len(days):,} closes. "
        "Cash earns zero. The account includes its recorded costs.",
        "",
        "| Approach | End ($) | Change | CAGR | Sharpe | MAR | Drawdown | Turnover ($) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        *rows,
        "",
        f"On {days[decision]:%d %b %Y}, the latest earlier list was dated {snapshot:%d %b %Y}. "
        f"The index stays in cash until the close on {days[entry]:%d %b %Y}. It then invests equal dollars "
        f"across {data['members']} names once and holds those fractions of shares to the end.",
        "",
        "This long-only price index assumes full fills without costs. It gives market context. "
        "Exposure, financing and order limits differ from the account, so the gap cannot measure skill. "
        "Turnover counts the index purchase once. Nothing is sold at the last mark.",
        "",
        "The comparisons use 252 observations a year, zero interest and no external market series. "
        "The table uses zero for Sharpe "
        "when returns have no measurable dispersion and for MAR when there is no drawdown. "
        "The saved paths are in `daily_controls.json`.",
        "",
    ]
    return Comparison(lines, tuple(data["basket"]))
