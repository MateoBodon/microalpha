"""A window starts a fresh account, never a fresh high-water mark."""

import random
from dataclasses import replace
from fractions import Fraction

import pandas as pd
import pytest

from microalpha.fold_index import FoldIndex, day, windows

START = pd.Timestamp("2020-01-02")
END = pd.Timestamp("2021-11-24")
FULL = list(windows(START, END, 189, 63))


def mark(win, level, offset=0):
    return {
        "timestamp": (win.test_start + pd.Timedelta(days=offset)).value,
        "equity": level,
    }


def test_inclusive_length_boundaries_and_holdout():
    assert len(FULL) == 7
    assert FULL[0].dates() == {
        "train_start": "2020-01-02",
        "train_end": "2020-07-09",
        "test_start": "2020-07-10",
        "test_end": "2020-09-10",
    }
    assert FULL[-1].test_end == pd.Timestamp("2021-09-23")
    assert len(list(windows(START, END + pd.Timedelta(days=1), 189, 63))) == 8
    assert len(list(windows(START, pd.Timestamp("2021-06-30"), 189, 63))) == 5
    for prev, cur in zip(FULL, FULL[1:]):
        assert cur.test_start - prev.test_end == pd.Timedelta(days=1)
        assert len(pd.date_range(cur.test_start, cur.test_end)) == 63


def test_one_day_test_must_fit():
    assert not list(windows(START, START + pd.Timedelta(days=1), 1, 1))
    assert len(list(windows(START, START + pd.Timedelta(days=2), 1, 1))) == 1


@pytest.mark.parametrize(
    "value", ["2020-01-03 12:00", "2020-01-04T00:00:00Z", "NaT", 0, True]
)
def test_reject_ambiguous_date(value):
    with pytest.raises((ValueError, TypeError)):
        day(value)


@pytest.mark.parametrize("n", [0, -1, True, 1.5])
def test_whole_calendar_days(n):
    with pytest.raises(ValueError):
        list(windows(START, END, 189, n))


def test_restart_preserves_return_and_actual_first_mark():
    index = FoldIndex(100)
    for win, local in zip(FULL[:4], (125, 80, 100, 99)):
        m = mark(win, local)
        info = index.append(win, [m], [{"timestamp": m["timestamp"]}])
        assert info["local_close"] == local
        assert m == mark(win, local)
    assert [row["equity"] for row in index.records] == [125, 100, 100, 99]
    assert [row["local_equity"] for row in index.records] == [125, 80, 100, 99]


def test_fraction_oracle_across_arbitrary_daily_paths():
    rng = random.Random(301)
    for _ in range(80):
        capital = rng.randrange(100, 900)
        level = Fraction(capital)
        index = FoldIndex(capital)
        expected = []
        for win in FULL:
            previous = capital
            path = []
            for i in range(8):
                current = rng.randrange(80, 120) * capital // 100
                path.append(mark(win, current, i))
                level *= Fraction(current, previous)
                previous = current
                expected.append(float(level))
            index.append(win, path, [])
        assert [row["equity"] for row in index.records] == pytest.approx(
            expected, rel=1e-13
        )


@pytest.mark.parametrize("invalid", [0, -1, float("inf"), float("nan"), True])
def test_invalid_levels_rejected_atomically(invalid):
    with pytest.raises(ValueError):
        FoldIndex(invalid)
    index = FoldIndex(100)
    with pytest.raises(ValueError):
        index.append(FULL[0], [mark(FULL[0], 120), mark(FULL[0], invalid, 1)], [])
    assert index.records == []


def test_ordering_and_account_boundary_checks():
    w = FULL[0]
    m = mark(w, 100)
    i = FoldIndex(100)
    cases = [
        ([], []),
        ([mark(w, 101, 63)], []),
        ([m, m], []),
        ([mark(w, 101, 1), m], []),
        ([m], [mark(w, 100, -1)]),
        ([dict(m, timestamp=float(m["timestamp"]))], []),
        ([m], [dict(m, timestamp=True)]),
    ]
    for marks, trades in cases:
        with pytest.raises(ValueError):
            i.append(w, marks, trades)
    assert i.records == []
    i.append(w, [m], [])
    with pytest.raises(ValueError):
        i.append(w, [m], [])
    with pytest.raises(ValueError):
        i.append(
            replace(FULL[1], train_end=FULL[1].test_start), [mark(FULL[1], 105)], []
        )
    # An excluded interval must retain its calendar ID in any diagnostics.
    assert i.append(FULL[2], [mark(FULL[2], 105)], [])["linked_close"] == 105
    assert [r["fold_id"] for r in i.records] == [0, 2]
