"""Independent reconstruction of the two synthetic examples. No simulator imports.

Exploits fixture-specific counts, fixed session calendar, no risk-limit
clipping, no score ties and no drawdown halt. Assertions reject violations.
"""

import collections
import csv
import json
import math
from datetime import date, timedelta
from pathlib import Path

import numpy as np

if not __debug__:
    raise RuntimeError("Do not disable validation assertions.")

HERE = Path(__file__).resolve().parent
FIX = HERE.parent / "data/sample"


def rows(path):
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


records = rows(FIX / "meta_sample.csv")
meta = {r["symbol"]: r for r in records}
assert len(meta) == len(records) == 6
symbols = sorted(meta)
px = {}
days = []
for s in symbols:
    raw = rows(FIX / "prices" / f"{s}.csv")
    calendar = [date.fromisoformat(r["date"]) for r in raw]
    if px:
        assert calendar == days
    days = calendar
    assert days == sorted(set(days))
    px[s] = np.array([float(r["close"]) for r in raw])
    assert np.isfinite(px[s]).all() and (px[s] > 0).all()
books = collections.defaultdict(dict)
for r in rows(FIX / "universe_sample.csv"):
    assert r["symbol"] not in books[date.fromisoformat(r["date"])]
    books[date.fromisoformat(r["date"])][r["symbol"]] = r


def erc(cols, t):
    # Independent scalar coordinate minimization. Equalize x_i(C x)_i=1.
    assert t >= 64
    if len(cols) == 1:
        return np.ones(1)
    data = np.stack([np.diff(np.log(px[s][t - 64 : t])) for s in cols])
    c = np.cov(data) + 1e-8 * np.eye(len(cols))
    x = 1 / np.sqrt(c.diagonal())
    for _ in range(250):
        for i in range(len(cols)):
            a = c[i, i]
            b = sum(c[i, j] * x[j] for j in range(len(cols)) if i != j)
            x[i] = (math.sqrt(b * b + 4 * a) - b) / (2 * a)
        if np.max(np.abs(x * (c @ x) - 1)) < 1e-13:
            return x / sum(x)
    raise AssertionError("Risk budgets unresolved")


def target(t, skip, top):
    eligible = [d for d in books if d < days[t]]
    if not eligible:
        return {}
    info = books[max(eligible)]
    ret = {}
    for s, r in info.items():
        if float(r["adv_20"]) < 1_500_000 or px[s][t - 1] < 10:
            continue
        i = t - 1 - 21 * skip
        assert i >= 126
        ret[s] = px[s][i] / px[s][i - 126] - 1
    # This fixture has four one-name sectors and one pair. With sample
    # standard deviations the pair always scores +/- 1/sqrt(2).
    assert len(ret) == 6
    z = {}
    for s, r in ret.items():
        group = [u for u in ret if info[s]["sector"] == info[u]["sector"]]
        assert len(group) <= 2
        assert len(set(ret[u] for u in group)) == len(group)
        z[s] = (
            r
            if len(group) == 1
            else math.copysign(
                1 / math.sqrt(2), r - ret[next(u for u in group if u != s)]
            )
        )
    assert len(set(z.values())) == 6
    lo = sorted(ret, key=lambda s: (-z[s], s))[: round(6 * top)]
    sh = sorted(ret, key=lambda s: (z[s], s))[: round(6 * 0.35)]
    assert not set(lo) & set(sh)
    pos = sum(max(0, z[s]) + 1e-9 for s in lo)
    neg = sum(abs(z[s]) + 1e-9 for s in sh)
    out = {}
    for names, total in ((lo, pos), (sh, -neg)):
        out.update(zip(names, erc(names, t) * total / (pos + neg)))
    return out


def sigma(x):
    return np.std(x[1:] / x[:-1] - 1)


def replay(start, span, skip, top, mode, stats):
    seq = [i for i, d in enumerate(days) if start <= d < start + timedelta(days=span)]
    q = dict.fromkeys(symbols, 0)
    last = cash = peak = 1_000_000.0
    trades = []
    rets = []
    pending = collections.defaultdict(dict)
    rng = np.random.Generator(np.random.PCG64(2025))
    for t in seq:
        day = days[t]
        prices = {s: px[s][t] for s in symbols}

        def mark():
            return cash + sum(q[s] * prices[s] for s in symbols)

        cash -= sum(
            max(-q[s], 0)
            * prices[s]
            * float(meta[s]["borrow_fee_annual_bps"])
            / 2_520_000
            for s in symbols
        )
        peak = max(peak, mark())
        assert mark() > 0.7 * peak
        for s, dq in sorted(pending.pop(t, {}).items()):
            if not dq:
                continue
            p = prices[s]
            adv = float(meta[s]["adv"])
            spread = float(meta[s]["spread_bps"])
            slid = 0
            if mode == "ioc":
                vol = max(1, sigma(px[s][t - 29 : t + 1]) * 10000)
                rate = min(1, 0.1 * spread / vol * adv / abs(dq))
                frac = min(1, rate * rng.uniform(0.8, 1.2))
                qty = max(1, math.floor(frac * abs(dq)))
                dq = qty if dq > 0 else -qty
            else:
                part = abs(dq) / adv
                slid = math.copysign(
                    max(spread / 2, 35 * part + 95 * math.sqrt(part)) * p / 10000, dq
                )
            q[s] += dq
            cash -= dq * (p + slid) + 0.0005 * abs(dq)
            trades.append((str(day), s, dq, p + slid))
            peak = max(peak, mark())
            assert mark() > 0.7 * peak
        value = mark()
        rets.append(value / last - 1)
        last = value
        if days[t - 1].month == day.month:
            continue
        w = target(t, skip, top)
        orders = {}
        for s in symbols:
            p = prices[s]
            desired = math.floor(abs(w.get(s, 0)) * value / p)
            cap = max(5, math.floor(15000 / (p * sigma(px[s][t - 20 : t + 1]))))
            if cap < desired:
                stats["vol_cap"] += 1
            qty = min(desired, cap)
            sign = 1 if w.get(s, 0) >= 0 else -1
            orders[s] = sign * qty - q[s]
        # Verify this fixture never needs the general reservation scaler.
        gross = sum(prices[s] * abs(q[s]) for s in symbols)
        net = sum(prices[s] * q[s] for s in symbols)
        for sign in [-1, 1]:
            worst = sign * net + sum(
                prices[s] * max(0, sign * orders[s]) for s in symbols
            )
            assert worst <= 1.5 * value
        assert (
            gross + sum(abs(orders[s] + q[s]) * prices[s] for s in symbols) <= 3 * value
        )
        session_count = min(2, seq[-1] - t)
        if session_count < 2 and any(orders.values()):
            stats["short_horizons"] += 1
        for i in range(session_count):
            for s, delta in orders.items():
                quantity, extra = divmod(abs(delta), session_count)
                pending[t + 1 + i][s] = (1 if delta > 0 else -1) * (
                    quantity + (i < extra)
                )
    return np.array(rets), trades


def verify_reference(root: Path, mode: str) -> dict:
    """Test-only arithmetic reference on the exact six synthetic series."""
    assert mode in {"ioc", "market"}
    stats = collections.Counter()
    panels = collections.defaultdict(list)
    sessions = collections.defaultdict(list)
    for r in rows(root / "grid_returns.csv"):
        assert r["phase"] == "train"
        sessions[int(r["fold"]), r["model"]].append(r["timestamp"])
        panels[int(r["fold"]), r["model"]].append(float(r["value"]))
    assert len(panels) == 28
    winners = []
    folds = json.loads((root / "folds.json").read_text())
    assert len(folds) == 7
    pooled = collections.defaultdict(list)
    train_err = 0.0
    oos = []
    test_calendar = []
    fills = []
    for i in range(7):
        start = date(2020, 1, 2) + timedelta(days=63 * i)
        expected = [
            f"{d} 00:00:00" for d in days if start <= d < start + timedelta(days=190)
        ]
        test_calendar.extend(
            (d - date(1970, 1, 1)).days * 86400000000000
            for d in days
            if start + timedelta(days=190) <= d < start + timedelta(days=253)
        )
        ranks = []
        for top in [0.35, 0.45]:
            for skip in [1, 2]:
                model = f"skip_months={skip}|top_frac={top:.4f}"
                rets, train_fills = replay(start, 190, skip, top, mode, stats)
                actual = np.array(panels[i, model])
                assert sessions[i, model] == expected
                assert len(actual) == len(rets) == 136
                err = np.max(np.abs(actual - rets))
                assert err < 1e-12, (
                    i,
                    model,
                    days[int(np.argmax(abs(actual - rets))) + days.index(start)],
                    err,
                )
                train_err = max(train_err, err)
                score = float(np.mean(rets) / np.std(rets) * np.sqrt(252))
                summary = next(
                    m for m in folds[i]["grid_summary"] if m["model"] == model
                )
                assert abs(summary["sharpe_ratio"] - score) < 1e-11 and summary[
                    "num_trades"
                ] == len(train_fills)
                ranks.append((score, skip, top))
                pooled[model].append(score)
        assert len(set(entry[0] for entry in ranks)) == 4
        _, skip, top = max(ranks)
        params = folds[i]["best_params"]
        assert params["skip_months"] == skip and params["top_frac"] == top
        winners.append((skip, top))
        rets, trades = replay(start + timedelta(days=190), 63, skip, top, mode, stats)
        oos.extend(rets)
        fills.extend(trades)
    ranking = json.loads((root / "selection_summary.json").read_text())
    assert len(ranking) == 4
    for model, row in zip(
        sorted(pooled, key=lambda name: -sum(pooled[name])), ranking, strict=True
    ):
        assert (
            row["model"] == model
            and abs(np.mean(pooled[model]) - row["mean_sharpe"]) < 1e-11
        )
    assert not stats
    observed = [
        json.loads(line) for line in (root / "trades.jsonl").read_text().splitlines()
    ]
    for (d, s, n, p), row in zip(fills, observed, strict=True):
        assert type(row["timestamp"]) is int and row["timestamp"] % 86400000000000 == 0
        assert row["side"] == ("BUY" if n > 0 else "SELL")
        assert abs(row["commission"] - 0.0005 * abs(n)) < 1e-12
        actual = str(
            date(1970, 1, 1) + timedelta(days=row["timestamp"] // 86400000000000)
        )
        assert (d, s, n) == (actual, row["symbol"], row["qty"]) and abs(
            p - row["price"]
        ) < 1e-10
    marks = rows(root / "equity_curve.csv")
    assert [int(r["timestamp"]) for r in marks] == test_calendar
    x = np.array([float(r["returns"]) for r in marks])
    err = np.max(np.abs(x - oos))
    assert err < 1e-12 and len(fills) == 130 and len(x) == 315
    return {
        "mode": mode,
        "training_returns": sum(map(len, panels.values())),
        "max_training_error": float(train_err),
        "winners": winners,
        "fills": len(fills),
        "test_returns": len(x),
        "max_test_error": float(err),
        "index": float(np.prod(1 + np.array(oos)) * 100),
    }
