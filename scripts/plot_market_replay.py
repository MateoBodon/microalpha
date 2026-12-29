"""Read a verified market replay from stdin and write the study’s interval plot to stdout."""

from __future__ import annotations

import hashlib
import json
import sys
from html import escape
from pathlib import Path


def signed(number: float, places: int) -> str:
    return f"{number:+.{places}f}".replace("-", "−")


def draw(report: dict) -> str:
    """Draw the published 2,198-session comparison. Refuse unrelated reports."""
    receipt = (
        Path(__file__).resolve().parents[1] / "docs/assets/market_case/receipt.json"
    )
    expected = hashlib.sha256(receipt.read_bytes()).hexdigest()
    if report["status"] != "pass" or report["receipt_sha256"] != expected:
        raise ValueError("Supply the verified v0.3 market case")
    info = report["replay"]
    # The ledger has 2,198 sessions. Without the input snapshot, the
    # first 20 rolling decisions depend on dates outside that ledger.
    expected_windows = 2198 if info["source_replayed"] else 2178
    if (
        info["observations"] != 2198
        or info["independent_decision_windows"] != expected_windows
    ):
        raise ValueError("Review the sample dates before plotting")
    estimates = info["excess_sharpe"]
    delta = estimates["strategy_net"] - estimates["market"]
    study = info["paired_excess_sharpe_delta_95"]
    intervals = study["by_expected_block_sessions"]
    blocks = ("5", "15", "60")
    if set(intervals) != set(blocks):
        raise ValueError("Review the block lengths before plotting")
    if estimates["market"] != estimates["static_risk_matched"]:
        raise ValueError("The benchmarks no longer have the same Sharpe ratio")
    if any(v["market"] != v["static_risk_matched"] for v in intervals.values()):
        raise ValueError("The benchmarks no longer have the same intervals")
    if not all(v["market"][0] < 0 < v["market"][1] for v in intervals.values()):
        raise ValueError("Review the headline and domain for the new evidence")
    ink, muted, accent = "#18343b", "#48616a", "#036758"
    ranges = []
    for block in blocks:
        low, high = intervals[block]["market"]
        length = (
            f"With blocks averaging {block} trading sessions"
            if not ranges
            else f"At {block} sessions"
        )
        ranges.append(
            f"{length}, the interval runs from {signed(low, 3)} to {signed(high, 3)}."
        )
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 436" '
        'width="880" height="436" role="img" aria-labelledby="title detail">',
        '<title id="title">Difference in Sharpe over cash, January 2017 to September 2025</title>',
        '<desc id="detail">For the daily rule relative to the fixed mix or the '
        f"US market, the annualized difference is {signed(delta, 3)}. "
        "All three paired 95% intervals include zero. " + " ".join(ranges) + "</desc>",
        '<rect width="880" height="436" rx="14" fill="#f7f8f4"/>',
        '<g font-family="Arial, Helvetica, sans-serif">',
    ]

    def label(x, y, s, size=18, color=ink, anchor="start", weight=400):
        out.append(
            f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
            f'text-anchor="{anchor}" fill="{color}">{escape(s)}</text>'
        )

    def pos(v):
        if not -0.30 <= v <= 0.50:
            raise ValueError("Value outside the reference axis")
        return round(214 + (v + 0.30) * 752, 2)

    label(34, 39, "MARKET RISK     /     JAN 2017 – SEP 2025", 15, accent, weight=700)
    label(34, 83, "The estimated advantage could be zero", 32, weight=700)
    label(34, 117, "Excess Sharpe difference and paired 95% intervals", 21, muted)
    label(34, 163, "Mean block", 17, muted)
    for t in range(-2, 5, 2):
        x = pos(t / 10)
        color = ink if t == 0 else "#cdd7d3"
        out.append(f'<path d="M{x} 175V353" stroke="{color}" stroke-width="1.5"/>')
        label(x, 163, signed(t / 10, 1) if t else "0", 17, muted, "middle")
    for row, block in enumerate(blocks):
        low, high = intervals[block]["market"]
        x1, x2, xm, y = pos(low), pos(high), pos(delta), 206 + 58 * row
        color = accent if block == "15" else muted
        label(34, y + 7, block + " sessions", 19, color, weight=700)
        out.extend(
            [
                f'<path d="M{x1} {y}H{x2}" stroke="{color}" stroke-width="4"/>',
                f'<path d="M{x1} {y - 9}v18 M{x2} {y - 9}v18" stroke="{color}" stroke-width="3"/>',
                f'<circle cx="{xm}" cy="{y}" r="8" fill="{color}" stroke="#f7f8f4" stroke-width="2"/>',
            ]
        )
    label(
        34,
        384,
        f"Each point is {signed(delta, 3)}. Both benchmarks give the same difference.",
        19,
    )
    label(
        34,
        412,
        f"{study['draws']:,} paired draws per block length. The sample is unchanged.",
        17,
        muted,
    )
    return "\n".join([*out, "</g></svg>"])


if __name__ == "__main__":
    print(draw(json.load(sys.stdin)))
