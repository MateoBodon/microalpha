"""Build a self-contained reader from the actual synthetic verifier trace.

    python -m microalpha replay-test --details | python scripts/build_replay_reader.py

The web page plays back these trials. It does not verify new reports.
"""

from __future__ import annotations

import json
import sys
from html import escape
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
# First disagreement can refer to a different field from the injected error.
# Descriptions explain the financial relationship behind each recorded check.
FIELDS = {
    "executed_weight": (
        "Exposure used today",
        "percent",
        "Thursday’s decision sets Friday’s exposure. The edited 141% is below the 150% cap. "
        "A range check would miss the change. Reading the previous row reveals it.",
    ),
    "decision_weight": (
        "Exposure chosen for next session",
        "percent",
        "At Friday’s close the rule divides its 10% volatility target by the new volatility "
        "estimate, up to a cap of 150%. The result applies at the next session.",
    ),
    "realized_vol_at_decision": (
        "Volatility estimate",
        "percent",
        "The estimate uses the last 21 excess returns through Friday’s close. "
        "Multiply their population standard deviation by the square root of 252. "
        "The replay has all 21 observations, though the chart shows only ten.",
    ),
    "signal_available_date": (
        "Date of the decision",
        "date",
        "The recorded signal must come from the immediately preceding session. "
        "An earlier date alone cannot establish that this was the decision used.",
    ),
    "commission": (
        "Commission",
        "cost",
        "Apply 0.35 basis points to the dollars traded. A small trade still costs money. "
        "Replacing the charge with zero breaks that relationship.",
    ),
    "total_cost": (
        "Total trading cost",
        "cost",
        "The three charges are commission, half the spread and market impact. "
        "An empty cell fails before the sum can be checked. Missing cost and zero cost mean different things.",
    ),
    "stressed_return_5x_cost": (
        "Return with five times the cost",
        "percent",
        "For this sensitivity check, subtract five times the trading cost from the gross return. "
        "A zero would erase the loss for the entire session.",
    ),
    "market": (
        "Market return",
        "percent",
        "Even the passive comparison has a check. Add the cash rate to the market excess return "
        "to recover the market’s total return for Friday.",
    ),
    "static_risk_matched": (
        "Fixed exposure benchmark",
        "percent",
        "The benchmark holds an exposure fixed from the calibration period. Changing one return "
        "moves the reported strategy-minus-benchmark statistic. Replaying the original calibration "
        "itself requires the source file.",
    ),
    "mkt_rf": (
        "Market excess return",
        "percent",
        "The new market return changes the 21-session volatility calculation. That is the first "
        "disagreement here. A failure points to a broken relationship, which may involve several cells.",
    ),
    "rf": (
        "Cash rate",
        "percent",
        "Gross return equals the cash rate plus today’s exposure times the excess return. "
        "The recorded gross return no longer adds up after the change to the cash rate.",
    ),
    "net_return": (
        "Net return",
        "percent",
        "Subtract trading cost from gross return to recover the day’s net result. "
        "Even with an updated file receipt, zero fails this calculation.",
    ),
    "turnover": (
        "Change in exposure",
        "percent",
        "Take the absolute difference between two consecutive executed weights. "
        "The two positions differ on Thursday and Friday, so turnover cannot be zero.",
    ),
    "participation": (
        "Share of daily volume",
        "volume",
        "Multiply turnover by $1 million and divide by the assumed $20 billion in daily volume. "
        "The trade is small enough to disappear at ordinary percentage precision.",
    ),
    "impact": (
        "Market impact",
        "cost",
        "The assumed impact rate is ten basis points times the square root of participation. "
        "Apply that rate to traded dollars, then compare with the edited charge.",
    ),
    "half_spread": (
        "Half the spread",
        "cost",
        "The model charges half a basis point on the dollars traded. "
        "Charging 1% of the entire portfolio would imply a much larger bill.",
    ),
}


def build(trace: dict[str, Any]) -> str:
    """Render only the complete, expected teaching fixture."""
    cases, rows = trace["cases"], trace["original_window"]
    if (
        trace["fixture"] != "synthetic_weekdays_2015_2018"
        or trace["clean_source_replay"] != "pass"
        or trace["session"] != "2017-03-03"
        or trace["observations"] != 521
        or trace["faults"] != len(FIELDS)
        or trace["v1_validator_rejections"] != 0
        or trace["public_verifier_rejections"] != len(FIELDS)
        or [case["field"] for case in cases] != list(FIELDS)
        or len(rows) != 10
        or rows[-1]["date"] != trace["session"]
        or rows[-2]["decision_weight"] != rows[-1]["executed_weight"]
        or cases[0]["altered"] != "1.41"
    ):
        raise ValueError("unexpected replay fixture or verdicts")
    options, results = [], []
    for i, case in enumerate(cases, start=1):
        key = case["field"]
        title, _, _ = FIELDS[key]
        if (
            case["v1_rejected"] is not False
            or case["replay_rejected"] is not True
            or not case["first_disagreement"]
            or rows[-1][key] != case["original"]
            or case["original"] == case["altered"]
        ):
            raise ValueError(f"inconsistent trial for {key}")
        options.append(f'<option value="{key}">{i:02d} · {escape(title)}</option>')
        results.append(
            f'<tr><th scope="row"><a href="#{key}">{escape(title)}</a>'
            f"<code>{key}</code></th>"
            f"<td>{escape(case['original'])}</td><td>{escape(case['altered']) or 'blank'}</td>"
            f"<td>{escape(case['first_disagreement'])}</td></tr>"
        )
    data = json.dumps({**trace, "fields": FIELDS}, ensure_ascii=True, allow_nan=False)
    template = (
        Path(__file__).with_name("replay_reader.html").read_text(encoding="utf-8")
    )
    return (
        template.replace("{{options}}", "\n".join(options))
        .replace("{{results}}", "\n".join(results))
        .replace("{{trace}}", data.replace("<", r"\u003c"))
    )


if __name__ == "__main__":
    destination = ROOT / "docs/assets/replay.html"
    destination.write_bytes(build(json.load(sys.stdin)).encode("utf-8"))
