from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from microalpha.broker import SimulatedBroker
from microalpha.data import CsvDataHandler, MultiCsvDataHandler, StrictDailyPanel
from microalpha.engine import Engine
from microalpha.events import SignalEvent
from microalpha.execution import Executor
from microalpha.portfolio import Portfolio


def _write(path: Path, rows: str) -> None:
    path.write_text("time,close\n" + rows, encoding="utf-8")


@pytest.mark.parametrize(
    "rows, reason",
    [
        (
            "2025-01-01,101\n2025-01-03,103\n2025-01-04,90\n2025-01-02,102\n",
            "strictly increasing",
        ),
        ("2025-01-02,102\n2025-01-02,109\n", "Duplicate timestamp"),
        ("2025-01-01,101\n,102\n2025-01-03,103\n", "Missing timestamp"),
        ("2025-01-01T09:30:00Z,101\n", "timezone-naive"),
        (
            "2025-01-01T09:30:00+01:00,101\n2025-01-02T09:30:00+02:00,102\n",
            "time zone",
        ),
    ],
)
def test_bad_calendar_fails_at_construction(tmp_path, rows, reason):
    _write(tmp_path / "B.csv", "2025-01-01,201\n")
    bad = tmp_path / "A.csv"
    _write(bad, rows)
    for mode in ("exact", "ffill"):
        for handler, symbols in (
            (CsvDataHandler, "A"),
            (MultiCsvDataHandler, ["B", "A"]),
        ):
            with pytest.raises((TypeError, ValueError), match=reason) as error:
                handler(tmp_path, symbols, mode=mode)
            assert str(bad) in str(error.value)


@pytest.mark.parametrize("mode", ["exact", "ffill"])
def test_replay_agrees_with_chronological_prefix(tmp_path, mode):
    prefix = "2025-01-01,101\n2025-01-02,102\n2025-01-03,103\n"
    _write(tmp_path / "B.csv", "2025-01-01,201\n2025-01-02,202\n")
    t1, t2, t3 = [ts.value for ts in pd.date_range("2025-01-01", periods=3)]
    for tail in ("", "2025-01-04,90\n", "2025-01-04,110\n"):
        _write(tmp_path / "A.csv", prefix + tail)
        for data in (
            CsvDataHandler(tmp_path, "A", mode=mode),
            MultiCsvDataHandler(tmp_path, ["A", "B"], mode=mode),
        ):
            events = list(data.stream())
            clock = [e.timestamp for e in events]
            assert clock == sorted(clock)
            assert [
                (e.timestamp, e.price)
                for e in events
                if e.symbol == "A" and e.timestamp <= t3
            ] == [(t1, 101), (t2, 102), (t3, 103)]
            assert data.get_recent_prices("A", t2, 2) == [101, 102]
            assert data.get_latest_price("A", t2) == 102
            assert data.get_latest_price("A", (t2 + t3) // 2) == (
                102 if mode == "ffill" else None
            )
            assert data.get_future_timestamps(t2, 1, symbol="A") == [t3]


def test_future_quote_cannot_change_the_first_fill(tmp_path):
    """The decision reads two closes. The next event fills one share."""
    t2, t3 = [ts.value for ts in pd.date_range("2025-01-02", periods=2)]
    prefix = "2025-01-01,101\n2025-01-02,102\n2025-01-03,103\n"

    class RisingClose:
        def on_market(self, event):
            if event.timestamp != t2:
                return []
            earlier, latest = data.get_recent_prices("A", t2, 2)
            if latest > earlier:
                return [SignalEvent(t2, "A", "LONG")]
            return []

    class Account(Portfolio):
        def on_fill(self, fill):
            fills.append((fill.timestamp, fill.qty, fill.price, fill.commission))
            super().on_fill(fill)

    for tail in ("", "2025-01-04,90\n", "2025-01-04,110\n"):
        _write(tmp_path / "A.csv", prefix + tail)
        data = CsvDataHandler(tmp_path, "A")
        fills = []
        account = Account(data, initial_cash=1000, default_order_qty=1)
        broker = SimulatedBroker(Executor(data, commission=0.25))
        Engine(
            data, RisingClose(), account, broker, rng=np.random.default_rng(11)
        ).run()
        assert fills == [(t3, 1, 103.0, 0.25)]
        assert [e["equity"] for e in account.equity_curve if e["timestamp"] == t3] == [
            999.75
        ]


def test_repeated_symbol_would_emit_two_events_for_one_quote(tmp_path):
    _write(tmp_path / "A.csv", "2025-01-01,101\n2025-01-02,102\n")
    with pytest.raises(ValueError, match="only once"):
        MultiCsvDataHandler(tmp_path, ["A", "A"])


def test_strict_daily_panel_keeps_its_calendar_diagnostic(tmp_path):
    _write(tmp_path / "A.csv", "2025-01-02,102\n2025-01-01,101\n")
    with pytest.raises(ValueError, match="Invalid daily panel dates for A"):
        StrictDailyPanel(tmp_path, ["A"])
