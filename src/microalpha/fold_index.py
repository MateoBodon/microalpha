"""A calendar and return index for separately funded simulations.

Each account starts flat. We chain its gains and losses, never the cash
that seeds the next account. This is not a self-financing trading ledger.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from numbers import Integral, Real
from typing import Any, Iterator, Mapping, Sequence

import pandas as pd

BASIS = "linked_independent_folds_v1"
_DAY = pd.Timedelta(days=1)


@dataclass(frozen=True)
class Window:
    fold_id: int
    train_start: pd.Timestamp
    train_end: pd.Timestamp
    test_start: pd.Timestamp
    test_end: pd.Timestamp

    def dates(self) -> dict[str, str]:
        return {
            name: str(getattr(self, name).date())
            for name in ("train_start", "train_end", "test_start", "test_end")
        }


def day(value: Any) -> pd.Timestamp:
    """Require an unambiguous daily label before inclusive date slicing."""
    if value is None or isinstance(value, Real):
        raise ValueError("Expected a daily label, not a numeric timestamp.")
    stamp = pd.Timestamp(value)
    if pd.isna(stamp) or stamp.tz is not None or stamp.normalize() != stamp:
        raise ValueError("Use a calendar date without a time or time zone.")
    return stamp


def windows(
    start: pd.Timestamp, end: pd.Timestamp, training_days: int, testing_days: int
) -> Iterator[Window]:
    """Preserve legacy starts. Each test contains exactly U calendar dates.

    Training length is a distance between inclusive endpoints, as in v1.
    Never extend a partial final test and never borrow a holdout day.
    """
    start, end = day(start), day(end)
    if any(
        isinstance(n, bool) or not isinstance(n, Integral)
        for n in (training_days, testing_days)
    ):
        raise ValueError("Use whole calendar days.")
    if min(training_days, testing_days) < 1 or end < start:
        raise ValueError("Invalid walk-forward schedule.")
    step = _DAY * testing_days
    test_start = start + _DAY * (training_days + 1)
    fold_id = 0
    while test_start + (step - _DAY) <= end:
        yield Window(
            fold_id,
            start,
            test_start - _DAY,
            test_start,
            test_start + (step - _DAY),
        )
        fold_id += 1
        start += step
        test_start += step


def _level(value: Any) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, Real)
        or not math.isfinite(value)
        or value <= 0
    ):
        raise ValueError(
            "A linked index needs finite positive opening and closing levels."
        )
    return float(value)


class FoldIndex:
    """Append complete test windows without mutating their local accounting."""

    def __init__(self, opening_cash: float):
        self.opening_cash = _level(opening_cash)
        self.records: list[dict[str, Any]] = []
        self._last: Window | None = None

    def append(
        self,
        window: Window,
        marks: Sequence[Mapping[str, Any]],
        trades: Sequence[Mapping[str, Any]],
    ) -> dict[str, int | float]:
        if not marks:
            raise ValueError("No equity marks in a scheduled test.")
        if (
            not window.train_start
            <= window.train_end
            < window.test_start
            <= window.test_end
        ):
            raise ValueError("Invalid test boundaries.")
        if self._last is not None and (
            window.fold_id <= self._last.fold_id
            or window.test_start <= self._last.test_end
        ):
            raise ValueError("Test windows overlap or arrive out of order.")

        linked_opening = (
            self.records[-1]["equity"] if self.records else self.opening_cash
        )
        staged: list[dict[str, Any]] = []
        timestamps: set[int] = set()
        previous = None
        for mark in marks:
            ts = mark["timestamp"]
            if isinstance(ts, bool) or not isinstance(ts, Integral):
                raise ValueError("An equity timestamp must be integer nanoseconds.")
            timestamp = int(ts)
            if (
                not window.test_start
                <= pd.Timestamp(timestamp, unit="ns")
                <= window.test_end
            ):
                raise ValueError("Equity mark outside its test window.")
            if previous is not None and timestamp <= previous:
                raise ValueError("Test timestamps must be strictly increasing.")
            previous = timestamp
            timestamps.add(timestamp)
            local = _level(mark["equity"])
            # Rebase once per mark, instead of multiplying daily return factors.
            # A cash-only restart must leave the previous close exactly unchanged.
            linked = (
                local
                if linked_opening == self.opening_cash
                else _level(linked_opening * (local / self.opening_cash))
            )
            staged.append(
                {
                    **mark,
                    "timestamp": timestamp,
                    "fold_id": window.fold_id,
                    "opening_cash": self.opening_cash,
                    "local_equity": local,
                    "equity": linked,
                }
            )
        for trade in trades:
            ts = trade.get("timestamp")
            if (
                isinstance(ts, bool)
                or not isinstance(ts, Integral)
                or ts not in timestamps
            ):
                raise ValueError(
                    "A fill has no matching equity mark in its test window."
                )
        self.records.extend(staged)
        self._last = window
        return {
            "opening_cash": self.opening_cash,
            "linked_opening": linked_opening,
            "linked_close": staged[-1]["equity"],
            "local_close": staged[-1]["local_equity"],
            "observations": len(staged),
            "trades": len(trades),
            "first_timestamp": staged[0]["timestamp"],
            "last_timestamp": staged[-1]["timestamp"],
        }
