"""Reconcile the bundled rolling example from dates, closes and signed fills.

Runs on the standard library alone. No simulator imports. Only the six bundled
series, the full seven-window schedule and two named execution modes are in
scope. This checks the economics of recorded orders, not the signal generator
or the provenance of an untrusted run.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import statistics
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal as D, DecimalException, localcontext
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
ASSETS = "ALFA BETA DELT EPSI GAMM ZETA".split()
DATA = ROOT / "data" / "sample"
FILES = [
    DATA / "meta_sample.csv",
    DATA / "universe_sample.csv",
    *(DATA / "prices" / f"{s}.csv" for s in ASSETS),
]
MODES = ("ioc", "market")
GRID = {
    f"skip_months={skip}|top_frac={top:.4f}": {"skip_months": skip, "top_frac": top}
    for top in (D("0.35"), D("0.45"))
    for skip in (1, 2)
}
OPEN = D(1_000_000)
MONEY = D("1e-6")
RATIO = D("1e-10")
ONE = timedelta(days=1)
BASIS = "linked_independent_folds_v1"


def need(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def number(value: Any) -> D:
    need(type(value) in (int, D, str), "expected a number")
    x = D(value)
    need(x.is_finite() and abs(x) < D("1e24"), "invalid or unbounded number")
    return x


def check(record: dict, key: str, expected: D | int, tol: D = RATIO) -> None:
    actual = number(record[key])
    need(abs(actual - expected) <= tol, f"{key}: got {actual}, expected {expected}")


def unique(fields: list[tuple[str, Any]]) -> dict:
    row = dict(fields)
    need(len(row) == len(fields), "duplicate JSON key")
    return row


def decode(text: str) -> Any:
    return json.loads(
        text, parse_float=number, parse_constant=number, object_pairs_hook=unique
    )


def table(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file, strict=True)
        fields = reader.fieldnames or []
        rows = list(reader)
    need(
        len(set(fields)) == len(fields) and bool(fields),
        f"invalid header in {path.name}",
    )
    need(
        all(None not in row and None not in row.values() for row in rows), "ragged CSV"
    )
    return rows


def stamp(day: date) -> int:
    return (day - date(1970, 1, 1)).days * 86_400_000_000_000


def weekdays(start: date, n: int) -> list[date]:
    return [start + i * ONE for i in range(n) if (start + i * ONE).weekday() < 5]


def sample_inputs(
    root: Path, manifest: dict, mode: str
) -> tuple[dict, dict, set[date]]:
    # The public input inventory is independent of the simulation's manifest.
    rows = table(ROOT / "configs/rolling_sample_checksums.csv")
    pinned = {row["role"]: row["sha256"] for row in rows}
    need(len(pinned) == len(rows) == 10, "wrong number of input checksums")
    roles = ["costs", "universe", *(f"close/{s}" for s in ASSETS)]
    actual = {
        role: hashlib.sha256(p.read_text(encoding="utf-8").encode()).hexdigest()
        for role, p in zip(roles, FILES, strict=True)
    }
    need(actual == {k: pinned[k] for k in roles}, "bundled synthetic fixtures changed")
    fingerprint = hashlib.sha256(
        json.dumps(actual, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    source = (ROOT / "configs/wfv_flagship_sample.yaml").read_text(encoding="utf-8")
    copies = list(root.glob("*.yaml"))
    expected = source.replace('limit_mode: "ioc"', f'limit_mode: "{mode}"')
    need(
        len(copies) == 1 and copies[0].read_text(encoding="utf-8") == expected,
        "unexpected sample config",
    )
    need(
        manifest["config_sha256"] == pinned[f"config/{mode}"],
        "config digest or execution mode",
    )
    need(
        manifest["unsafe_execution"] is False and manifest["run_invalid"] is False,
        "invalid run",
    )
    info = manifest["walkforward"]
    need(
        info["panel_sha256"] == fingerprint and info["input_kind"] == "synthetic",
        "unrecognized daily inputs",
    )
    need(info["execution_mode"] == mode, "wrong execution mode")
    need(
        info["aggregate_basis"] == BASIS and info["strict_daily"] is True, "wrong basis"
    )
    for key, n in (
        ("training_days_inclusive", 190),
        ("testing_days_inclusive", 63),
        ("scheduled_windows", 7),
        ("scored_windows", 7),
    ):
        check(info, key, n, D(0))
    meta = {r["symbol"]: r for r in table(FILES[0])}
    snapshots = {date.fromisoformat(r["date"]) for r in table(FILES[1])}
    closes = {
        s: {date.fromisoformat(r["date"]): D(r["close"]) for r in table(path)}
        for s, path in zip(ASSETS, FILES[2:], strict=True)
    }
    return meta, closes, snapshots


def score(returns: list[D]) -> D:
    return statistics.mean(returns) / statistics.pstdev(returns) * D(252).sqrt()


def training(root: Path, info: dict, folds: list[dict]) -> None:
    """Recompute each selection from the supplied training panel, never test P&L."""
    panels: dict = defaultdict(dict)
    for r in table(root / "grid_returns.csv"):
        k = (int(r["fold"]), r["model"])
        ts = r["timestamp"]
        need(
            r["phase"] == "train" and r["panel_id"] == f"{k[0]}:{ts}",
            "training panel label",
        )
        need(ts not in panels[k], "duplicate training observation")
        panels[k][ts] = number(r["value"])
    draws = decode((root / "bootstrap.json").read_text(encoding="utf-8"))
    checks = decode((root / "reality_check.json").read_text(encoding="utf-8"))
    need(
        checks["scope"] == "individual_training_windows_only"
        and len(checks["folds"]) == 7,
        "training scope",
    )
    need(
        len(draws) == 5600 and all(number(x) >= 0 for x in draws),
        "invalid training draws",
    )
    all_scores: dict = defaultdict(list)
    for i, fold in enumerate(folds):
        start = date(2020, 1, 2) + 63 * i * ONE
        test = start + 190 * ONE
        expected = [d.isoformat() for d in (start, test - ONE, test, test + 62 * ONE)]
        need(
            [fold[k] for k in ("train_start", "train_end", "test_start", "test_end")]
            == expected,
            "wrong schedule",
        )
        check(fold, "fold_id", i, D(0))
        need(
            fold["selection_status"] == "selected" and fold["grid_exclusions"] == [],
            "unsupported fold",
        )
        dates = [f"{d} 00:00:00" for d in weekdays(start, 190)]
        rows = fold["grid_summary"]
        need(
            len(rows) == 4 and {r["model"] for r in rows} == set(GRID),
            "incomplete grid",
        )
        for r in rows:
            model = r["model"]
            panel = panels.pop((i, model))
            need(list(panel) == dates, "training dates or order")
            need(
                r["params"] == GRID[model]
                and type(r["num_trades"]) is int
                and r["num_trades"] > 0,
                "unsupported training result",
            )
            values = list(panel.values())
            check(r, "observations", len(values), D(0))
            check(r, "ann_vol", statistics.pstdev(values) * D(252).sqrt())
            s = score(values)
            check(r, "sharpe_ratio", s)
            all_scores[model].append(s)
        best = max(GRID, key=lambda m: all_scores[m][-1])
        check(fold["train_metrics"], "sharpe_ratio", all_scores[best][-1])
        # Studentization uses sample SD here, population SD for annual Sharpe.
        summary = checks["folds"][i]
        need(
            summary["method"] == "stationary" and summary["best_candidate"] == best,
            "training test label",
        )
        for k, v in {
            "fold_id": i,
            "block_length": 20,
            "num_bootstrap": 800,
            "num_models": 4,
            "draw_count": 800,
            "draw_offset": i * 800,
        }.items():
            check(summary, k, v, D(0))
        observed = max(D(0), all_scores[best][-1]) * (D(len(dates) - 1) / 252).sqrt()
        check(summary, "observed_max_statistic", observed)
        hits = sum(x >= observed for x in draws[i * 800 : (i + 1) * 800])
        p = D(hits + 1) / 801
        check(summary, "p_value", p)
        check(fold, "reality_check_pvalue", p)
        check(fold["reality_check"], "p_value", p)
        need(
            all(fold["best_params"][k] == v for k, v in GRID[best].items()),
            "wrong fold winner",
        )
    need(not panels, "unexpected training series")
    ranking = decode((root / "selection_summary.json").read_text(encoding="utf-8"))
    ordered = sorted(GRID, key=lambda m: statistics.mean(all_scores[m]), reverse=True)
    need([r["model"] for r in ranking] == ordered, "wrong ranking")
    for r in ranking:
        need(
            r["eligible"] is True
            and r["folds"] == list(range(7))
            and r["params"] == GRID[r["model"]],
            "missing training support",
        )
        check(r, "mean_sharpe", statistics.mean(all_scores[r["model"]]))
    need(
        info["selected_model"] == ordered[0]
        and info["selected_params"] == GRID[ordered[0]],
        "wrong aggregate winner",
    )


def execution_cost(price: D, shares: D, meta: dict) -> D:
    """Adverse dollars per share for a market order, signed by trade direction."""
    participation = abs(shares) / D(meta["adv"])
    bps = max(D(meta["spread_bps"]) / 2, 35 * participation + 95 * participation.sqrt())
    return (price * bps / 10_000).copy_sign(shares)


@dataclass
class Account:
    cash: D = OPEN
    positions: dict[str, D] = field(default_factory=lambda: dict.fromkeys(ASSETS, D(0)))
    borrow: D = D(0)
    commission: D = D(0)
    slippage: D = D(0)
    turnover: D = D(0)
    extra: D = D(0)

    def carry(self, prices: dict, meta: dict) -> None:
        for s, q in self.positions.items():
            if q < 0:
                fee = (
                    -q * prices[s] * D(meta[s]["borrow_fee_annual_bps"]) / 10_000 / 252
                )
                self.cash -= fee
                self.borrow += fee

    def fill(self, row: dict, prices: dict, meta: dict, mode: str) -> None:
        s = row["symbol"]
        q = number(row["qty"])
        need(q != 0 and int(q) == q and s in ASSETS, "invalid symbol or size")
        need(row["side"] == ("BUY" if q > 0 else "SELL"), "wrong side")
        commission = abs(q) * D("0.0005")
        market = execution_cost(prices[s], q, meta[s])
        slip = market if mode == "market" else D(0)
        price = prices[s] + slip
        check(row, "price", price)
        check(row, "slippage", slip)
        check(row, "commission", commission)
        self.cash -= q * price + commission
        self.positions[s] += q
        check(row, "inventory", self.positions[s], D(0))
        check(row, "cash", self.cash, MONEY)
        self.commission += commission
        self.slippage += q * slip
        self.turnover += abs(q * price)
        # Counterfactual: charge the market model on the recorded fills,
        # with exactly the same quantities, dates and per-share fees.
        self.extra += q * (market - slip)

    def mark(self, prices: dict) -> tuple[D, D, D]:
        values = [q * prices[s] for s, q in self.positions.items()]
        equity = self.cash + sum(values)
        need(equity > self.extra, "bankrupt test account")
        return equity, sum(values) / equity, sum(map(abs, values)) / equity


def decisions(
    fold: dict, sessions: list[date], snapshots: set[date], fills: dict
) -> list[dict]:
    """The fixture decides on the first weekday and slices on the next two."""
    expected = [
        i for i, d in enumerate(sessions) if i and sessions[i - 1].month != d.month
    ]
    rows = fold["filter_diagnostics"]["per_rebalance"]
    need(len(rows) == len(expected) == 2, "missing rebalance")
    allowed = set()
    detail = []
    for i, r in zip(expected, rows, strict=True):
        d = sessions[i]
        prior = max(x for x in snapshots if x < d)
        need(
            r["decision_at"] == f"{d}T00:00:00"
            and r["prices_through"] == f"{sessions[i-1]}T00:00:00"
            and r["snapshot_date"] == str(prior),
            "incorrect as-of dates",
        )
        following = sessions[i + 1 : i + 3]
        allowed.update(stamp(day) for day in following)
        detail.append(
            {
                "decision": str(d),
                "previous": str(sessions[i - 1]),
                "universe": str(prior),
                "sessions": [str(day) for day in following],
            }
        )
    actual = {stamp(d) for d in sessions if stamp(d) in fills}
    need(actual == allowed, "fills must be on both subsequent sessions")
    return detail


def verify(root: Path, mode: str) -> dict:
    """A second implementation, rounded only for display."""
    with localcontext() as ctx:
        ctx.prec = 48
        return _verify(root, mode)


def _verify(root: Path, mode: str) -> dict:
    def read(name: str) -> Any:
        return decode((root / f"{name}.json").read_text(encoding="utf-8"))

    manifest = read("manifest")
    meta, closes, snapshots = sample_inputs(root, manifest, mode)
    folds = read("folds")
    integrity = read("integrity")
    need(
        integrity["ok"] is True and len(integrity["checks"]) == len(folds) == 7,
        "invalid test count",
    )
    training(root, manifest["walkforward"], folds)
    marks = table(root / "equity_curve.csv")
    returns = table(root / "oos_returns.csv")
    need(len(marks) == len(returns) == 315, "wrong number of marks")
    fills: dict = defaultdict(list)
    previous_ts = -1
    for line in (root / "trades.jsonl").read_text(encoding="utf-8").splitlines():
        trade = decode(line)
        ts = trade["timestamp"]
        need(type(ts) is int and ts >= previous_ts, "out-of-order fill")
        fills[ts].append(trade)
        previous_ts = ts

    runs = []
    path = []
    accounts = []
    linked = peak = fixed = OPEN
    drawdown = D(0)
    for index, fold in enumerate(folds):
        a = Account()
        prior = prior_fixed = OPEN
        sessions = weekdays(date.fromisoformat(fold["test_start"]), 63)
        decision_dates = decisions(fold, sessions, snapshots, fills)
        start = linked
        local_returns = []
        n = 0
        for d in sessions:
            mark = marks[len(path)]
            oos = returns[len(path)]
            ts = stamp(d)
            need(
                mark["timestamp"] == oos["timestamp"] == str(ts),
                "incorrect or duplicate date",
            )
            need(mark["fold_id"] == str(index), "misplaced mark")
            check(mark, "opening_cash", OPEN, D(0))
            prices = {s: closes[s][d] for s in ASSETS}
            a.carry(prices, meta)
            today = fills.pop(ts, [])
            n += len(today)
            for trade in today:
                a.fill(trade, prices, meta, mode)
            local, net, gross = a.mark(prices)
            # Chain daily factors independently of the simulator's rebasing.
            r = local / prior - 1
            linked *= 1 + r
            fixed *= (local - a.extra) / prior_fixed
            prior = local
            prior_fixed = local - a.extra
            peak = max(peak, linked)
            drawdown = max(drawdown, 1 - linked / peak)
            check(mark, "local_equity", local, MONEY)
            check(mark, "equity", linked, MONEY)
            check(mark, "exposure", net)
            check(mark, "gross_exposure", gross)
            check(mark, "returns", r)
            check(oos, "returns", r)
            local_returns.append(r)
            path.append(
                {
                    "date": str(d),
                    "fold": index,
                    "local": local,
                    "index": linked / 10_000,
                    "fixed_fills_index": fixed / 10_000,
                    "return": r,
                    "drawdown": 1 - linked / peak,
                    "net": net,
                    "gross": gross,
                    "fills": len(today),
                }
            )
        link = fold["link"]
        for key, value in {
            "first_timestamp": stamp(sessions[0]),
            "last_timestamp": stamp(sessions[-1]),
            "trades": n,
            "observations": len(sessions),
            "opening_cash": OPEN,
        }.items():
            check(link, key, value, D(0))
        for k, x in (
            ("local_close", prior),
            ("linked_close", linked),
            ("linked_opening", start),
        ):
            check(link, k, x, MONEY)
        test = fold["test_metrics"]
        check(test, "sharpe_ratio", score(local_returns))
        check(test, "final_equity", prior, MONEY)
        check(test, "num_trades", n, D(0))
        check(test, "total_turnover", a.turnover, MONEY)
        receipt = integrity["checks"][index]
        need(
            receipt["ok"] is True
            and receipt["fold"] == index
            and receipt["phase"] == "test",
            "failed fold check",
        )
        details = receipt["details"]
        for k, x in (
            ("final_equity", prior),
            ("initial_equity", OPEN),
            ("borrow_cost_total", a.borrow),
            ("commission_total", a.commission),
            ("slippage_total", a.slippage),
            ("turnover", a.turnover),
        ):
            check(details, k, x, MONEY)
        check(details, "num_trades", n, D(0))
        runs.append(
            {
                "start": str(sessions[0]),
                "end": str(sessions[-1]),
                "decisions": decision_dates,
                "open_index": start / 10_000,
                "close_index": linked / 10_000,
                "local": prior,
                "fixed_fills_index": fixed / 10_000,
                "fills": n,
                "borrow": a.borrow,
                "turnover": a.turnover,
                "slippage": a.slippage,
                "commission": a.commission,
                "repricing": a.extra,
                "skip": fold["best_params"]["skip_months"],
                "top": fold["best_params"]["top_frac"],
            }
        )
        accounts.append(a)
    need(not fills, "fill outside tests")
    m = read("metrics")
    need(m["aggregate_basis"] == BASIS, "incorrect metrics basis")
    values = [d["return"] for d in path]
    for k, v in (
        ("num_trades", sum(d["fills"] for d in path)),
        ("observations", len(path)),
        ("traded_days", sum(bool(d["fills"]) for d in path)),
        ("opening_equity", OPEN),
    ):
        check(m, k, v, D(0))
    for key, value in (
        ("sharpe_ratio", score(values)),
        ("max_drawdown", drawdown),
        ("avg_exposure", statistics.mean(d["net"] for d in path)),
        ("avg_gross_exposure", statistics.mean(d["gross"] for d in path)),
        ("max_net_exposure", max(abs(d["net"]) for d in path)),
        ("max_gross_exposure", max(d["gross"] for d in path)),
        ("ann_vol", statistics.pstdev(values) * D(252).sqrt()),
        ("cagr", (linked / OPEN) ** (D(252) / len(path)) - 1),
    ):
        check(m, key, value)
    totals = {
        "final_equity": linked,
        "borrow_cost_total": sum(a.borrow for a in accounts),
        "commission_total": sum(a.commission for a in accounts),
        "slippage_total": sum(a.slippage for a in accounts),
        "total_turnover": sum(a.turnover for a in accounts),
    }
    for key, value in totals.items():
        check(m, key, value, MONEY)
    result = {
        "mode": mode,
        "sessions": len(path),
        "fills": m["num_trades"],
        "training_scores": 28,
        "index": linked / 10_000,
        "fixed_fills_index": fixed / 10_000,
        "extra_cost_fixed_fills": sum(a.extra for a in accounts),
        "max_drawdown": drawdown,
        **totals,
    }
    return {"summary": result, "folds": runs, "daily": path}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "root", type=Path, help="one complete synthetic WFV run directory"
    )
    parser.add_argument("--mode", choices=list(MODES), default="ioc")
    parser.add_argument(
        "--details",
        action="store_true",
        help="include the daily path and fold summaries",
    )
    args = parser.parse_args()
    try:
        audit = verify(args.root, args.mode)
    except (
        KeyError,
        TypeError,
        ValueError,
        DecimalException,
        IndexError,
        OSError,
        csv.Error,
    ) as err:
        parser.error(f"audit failed: {err}")
    print(
        json.dumps(
            audit if args.details else audit["summary"],
            default=float,
            indent=2,
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
