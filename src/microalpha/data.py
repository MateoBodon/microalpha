# microalpha/data.py
from __future__ import annotations

import heapq
import numbers
from pathlib import Path
from typing import Dict, Iterable, Iterator, List, Optional, Sequence, cast

import numpy as np
import pandas as pd

from .events import MarketEvent


class DataHandler:
    """
    Base class for data handlers.
    """

    @staticmethod
    def _validate_times(dates: pd.DatetimeIndex, path: Path) -> None:
        """All views of one symbol must share a single chronological index."""
        if dates.tz is not None:
            raise ValueError(f"{path} requires timezone-naive timestamps.")
        if dates.hasnans:
            raise ValueError(f"Missing timestamp in {path}.")
        if not dates.is_monotonic_increasing:
            raise ValueError(f"Timestamps must be strictly increasing in {path}.")
        if not dates.is_unique:
            raise ValueError(f"Duplicate timestamp in {path}.")

    def stream(self) -> Iterator[MarketEvent]:
        raise NotImplementedError("stream() must be implemented")

    def set_date_range(
        self, start_date, end_date
    ) -> None:  # pragma: no cover - interface stub
        raise NotImplementedError("set_date_range() must be implemented")


class CsvDataHandler(DataHandler):
    """Read one symbol in strictly increasing time order.

    Use unique, timezone-naive timestamps on the simulator's common clock.
    Validation precedes any date slicing or event delivery.
    """

    def __init__(self, csv_dir: Path, symbol: str, mode: str = "exact"):
        self.csv_dir = csv_dir
        self.symbol = symbol
        self.file_path = self.csv_dir / f"{self.symbol}.csv"
        # load the full dataset here
        self.full_data = self._load_data()
        # hold the subset of data for a specific backtest period
        self.data = self.full_data
        self.mode = mode

    def _load_data(self) -> Optional[pd.DataFrame]:
        """Loads the entire CSV into a dataframe, returns it."""
        try:
            df = pd.read_csv(self.file_path, index_col=0, parse_dates=True)
        except FileNotFoundError as exc:
            raise FileNotFoundError(f"Data file not found: {self.file_path}") from exc

        if df is None or df.empty:
            return None
        if "close" not in df.columns:
            raise ValueError(f"Expected 'close' column in {self.file_path}")
        if not isinstance(df.index, pd.DatetimeIndex):
            raise TypeError(
                f"CSV index must be datetimes without time zones in {self.file_path}."
            )
        self._validate_times(df.index, self.file_path)
        return df

    def set_date_range(self, start_date, end_date):
        """
        Sets the active data to a subset of the full dataset.
        This is the key method for walk-forward validation.
        """
        if self.full_data is None:
            self.data = None
        else:
            self.data = self.full_data.loc[start_date:end_date]

    def stream(self) -> Iterator[MarketEvent]:
        """Yield ``MarketEvent`` instances ordered by timestamp."""
        if self.data is None:
            return

        for row in self.data.itertuples():
            ts_int = self._to_int_timestamp(row.Index)
            volume = float(getattr(row, "volume", 0.0))
            price = cast(float, row.close)
            yield MarketEvent(ts_int, self.symbol, price, volume)

    def get_latest_price(self, symbol: str, timestamp: int):
        """Return the price for ``symbol`` according to the configured lookup mode."""
        if symbol != self.symbol or self.data is None:
            return None

        ts = self._to_datetime(timestamp)

        if self.mode == "exact":
            try:
                close_value = cast(float, self.data.loc[ts, "close"])
                return close_value
            except KeyError:
                return None

        idx = int(self.data.index.searchsorted(ts, side="right")) - 1
        if idx < 0:
            return None
        close_value = cast(float, self.data.iloc[idx]["close"])
        return close_value

    def get_future_timestamps(
        self, start_timestamp: int, n: int, symbol: str | None = None
    ) -> List[int]:
        """
        Gets the next `n` timestamps from the data starting after a given timestamp.
        For direct projections onto known times. The engine waits for observations.
        """
        if self.data is None or (symbol is not None and symbol != self.symbol):
            return []

        # Get the index of all future dates
        ts = self._to_datetime(start_timestamp)
        future_dates = self.data.index[self.data.index > ts]

        # Return the next n dates, or fewer if we are at the end of the data
        return [self._to_int_timestamp(idx) for idx in future_dates[:n]]

    # --- Extensions for sizing/execution models ---
    def get_recent_prices(
        self, symbol: str, end_timestamp: int, lookback: int
    ) -> List[float]:
        if symbol != self.symbol or self.data is None or lookback <= 0:
            return []
        ts = self._to_datetime(end_timestamp)
        df = self.data.loc[:ts]
        if df.empty:
            return []
        return [float(x) for x in df["close"].iloc[-lookback:].tolist()]

    def get_volume_at(self, symbol: str, timestamp: int) -> Optional[float]:
        if symbol != self.symbol or self.data is None:
            return None
        ts = self._to_datetime(timestamp)
        try:
            if "volume" not in self.data.columns:
                return None
            value = self.data.loc[ts, "volume"]
            if isinstance(value, pd.Series):
                if value.empty:
                    return None
                value = value.iloc[0]
            if isinstance(value, numbers.Real):
                return float(value)
            return None
        except KeyError:
            return None

    @staticmethod
    def _to_int_timestamp(value) -> int:
        if isinstance(value, (int, float)):
            return int(value)
        if isinstance(value, pd.Timestamp):
            return int(value.value)
        return int(pd.Timestamp(value).value)

    @staticmethod
    def _to_datetime(value) -> pd.Timestamp:
        if isinstance(value, pd.Timestamp):
            return value
        return pd.to_datetime(value)


class MultiCsvDataHandler(DataHandler):
    """Multi-asset CSV handler that synchronises events across symbols.

    Supply each symbol once. Each `<csv_dir>/<symbol>.csv` file needs a
    `close` column and strictly increasing timezone-naive timestamps on a
    common clock. Different symbols can share an event time.
    """

    def __init__(self, csv_dir: Path, symbols: Sequence[str], mode: str = "ffill"):
        self.csv_dir = csv_dir
        self.symbols = list(symbols)
        if len(self.symbols) != len(set(self.symbols)):
            raise ValueError("List each CSV symbol only once.")
        self.mode = mode
        self.full_frames: Dict[str, Optional[pd.DataFrame]] = {
            s: self._load_single(s) for s in self.symbols
        }
        self.frames: Dict[str, Optional[pd.DataFrame]] = dict(self.full_frames)
        # Compatibility flags with single-asset handler
        self.full_data: Optional[pd.DataFrame] = None
        self.data: Optional[pd.DataFrame] = pd.DataFrame()

    def _load_single(self, symbol: str) -> Optional[pd.DataFrame]:
        path = self.csv_dir / f"{symbol}.csv"
        try:
            df = pd.read_csv(path, index_col=0, parse_dates=True)
        except FileNotFoundError as exc:
            raise FileNotFoundError(f"Data file not found: {path}") from exc
        if df is None or df.empty:
            return None
        if "close" not in df.columns:
            raise ValueError(f"Expected 'close' column in {path}")
        if not isinstance(df.index, pd.DatetimeIndex):
            raise TypeError(
                f"CSV index must be datetimes without time zones in {path}."
            )
        self._validate_times(df.index, path)
        return df

    def set_date_range(self, start_date, end_date) -> None:
        for sym, df in self.full_frames.items():
            if df is None:
                self.frames[sym] = None
            else:
                self.frames[sym] = df.loc[start_date:end_date]

    def _iter_union_index(self) -> Iterator[pd.Timestamp]:
        arrays = [
            df.index.astype("datetime64[ns]").view("i8")
            for df in self.frames.values()
            if df is not None
        ]
        for ts_int in self._merge_timestamp_arrays(arrays):
            yield pd.Timestamp(ts_int, unit="ns")

    @staticmethod
    def _merge_timestamp_arrays(arrays: Sequence[np.ndarray]) -> Iterator[int]:
        iterables = [iter(arr) for arr in arrays if len(arr)]
        if not iterables:
            return
        last: Optional[int] = None
        for value in heapq.merge(*iterables):
            ts_int = int(value)
            if last != ts_int:
                last = ts_int
                yield ts_int

    def _build_states(self) -> Dict[str, "_SymbolState"]:
        states: Dict[str, "_SymbolState"] = {}
        for sym in self.symbols:
            df = self.frames.get(sym)
            if df is None or df.empty:
                continue
            timestamps = df.index.astype("datetime64[ns]").view("i8")
            prices = df["close"].to_numpy(dtype=float)
            states[sym] = _SymbolState(timestamps=timestamps, prices=prices)
        return states

    def stream(self) -> Iterator[MarketEvent]:
        if not self.frames:
            return
        states = self._build_states()
        if not states:
            return
        arrays = [state.timestamps for state in states.values()]
        for ts_int in self._merge_timestamp_arrays(arrays):
            for sym in self.symbols:
                state = states.get(sym)
                if state is None:
                    continue
                price = state.price_at(ts_int, mode=self.mode)
                if price is None:
                    continue
                yield MarketEvent(
                    ts_int, sym, price, 0.0, observed=state.last_ts == ts_int
                )

    def get_latest_price(self, symbol: str, timestamp: int):
        df = self.frames.get(symbol)
        if df is None:
            return None
        ts = CsvDataHandler._to_datetime(timestamp)
        return self._lookup_price(df, ts)

    def get_future_timestamps(
        self, start_timestamp: int, n: int, symbol: str | None = None
    ) -> List[int]:
        # A dated projection can only use actual quotes for the order symbol.
        ts = CsvDataHandler._to_datetime(start_timestamp)
        if symbol is not None:
            frame = self.frames.get(symbol)
            if frame is None:
                return []
            future = frame.index[frame.index > ts]
            return [CsvDataHandler._to_int_timestamp(t) for t in future[:n]]
        union = list(self._iter_union_index())
        idx = pd.Index(union).searchsorted(ts, side="right")
        return [CsvDataHandler._to_int_timestamp(t) for t in union[idx : idx + n]]

    def _lookup_price(self, df: pd.DataFrame, ts: pd.Timestamp) -> Optional[float]:
        if self.mode == "exact":
            try:
                return cast(float, df.loc[ts, "close"])
            except KeyError:
                return None
        idx = int(df.index.searchsorted(ts, side="right")) - 1
        if idx < 0:
            return None
        return cast(float, df.iloc[idx]["close"])

    # --- Extensions for sizing/execution models ---
    def get_recent_prices(
        self, symbol: str, end_timestamp: int, lookback: int
    ) -> List[float]:
        df = self.frames.get(symbol)
        if df is None or lookback <= 0:
            return []
        ts = CsvDataHandler._to_datetime(end_timestamp)
        window = df.loc[:ts]
        if window is None or window.empty:
            return []
        series = window["close"].iloc[-lookback:]
        return [float(x) for x in series.tolist()]

    def get_volume_at(self, symbol: str, timestamp: int) -> Optional[float]:
        df = self.frames.get(symbol)
        if df is None:
            return None
        ts = CsvDataHandler._to_datetime(timestamp)
        if "volume" not in df.columns:
            return None
        try:
            value = df.loc[ts, "volume"]
            if isinstance(value, pd.Series):
                if value.empty:
                    return None
                value = value.iloc[0]
            if isinstance(value, numbers.Real):
                return float(value)
            return None
        except KeyError:
            return None


def daily_panel_symbols(symbols: Iterable[str]) -> List[str]:
    if isinstance(symbols, str):
        raise ValueError("Declare daily panel symbols as a collection.")
    names = []
    for name in symbols:
        if not isinstance(name, str) or "/" in name or "\\" in name:
            raise ValueError("Invalid daily symbol label.")
        names.append(name.strip().upper())
    if not names or not all(names) or len(set(names)) != len(names):
        raise ValueError("Declare a nonempty panel of unique symbols.")
    return sorted(names)


class StrictDailyPanel(MultiCsvDataHandler):
    """Fixed, balanced panel of positive closes at naive UTC-midnight labels.

    Never construct symbols from future universe membership. Validate the
    common calendar once, before any selection, warmup or test slicing.
    """

    @staticmethod
    def _validate_times(dates: pd.DatetimeIndex, path: Path) -> None:
        if (
            dates.tz is not None
            or dates.hasnans
            or not dates.is_normalized
            or not dates.is_unique
            or not dates.is_monotonic_increasing
        ):
            raise ValueError(f"Invalid daily panel dates for {path.stem}.")

    def __init__(self, csv_dir: Path, symbols: Sequence[str]):
        super().__init__(csv_dir, daily_panel_symbols(symbols), mode="exact")
        calendar: pd.Index | None = None
        for name, frame in self.full_frames.items():
            if frame is None:
                raise ValueError(f"Empty daily panel file for {name}.")
            dates = frame.index
            if calendar is not None and not dates.equals(calendar):
                raise ValueError(f"Daily panel calendar mismatch for {name}.")
            calendar = dates
            close = frame["close"]
            if not pd.api.types.is_numeric_dtype(close) or pd.api.types.is_bool_dtype(
                close
            ):
                raise ValueError(f"Non-numeric daily closes for {name}.")
            values = close.to_numpy(dtype=float)
            if not np.isfinite(values).all() or (values <= 0).any():
                raise ValueError(f"Invalid daily closes for {name}.")

    def get_recent_prices(
        self, symbol: str, end_timestamp: int, lookback: int
    ) -> list[float]:
        """Use the same available prehistory for sizing and ranking."""
        frame = self.full_frames.get(symbol)
        if frame is None or lookback <= 0:
            return []
        ts = pd.Timestamp(end_timestamp, unit="ns")
        return frame.loc[:ts, "close"].tail(lookback).to_numpy(dtype=float).tolist()

    def history_before(self, start: pd.Timestamp) -> dict[str, object]:
        """Read only the fixed panel's observations strictly before a window."""
        frame = self.full_frames[self.symbols[0]]
        assert frame is not None
        history, through = self.warmup(frame.index[0], start - pd.Timedelta(days=1))
        return {"warmup_history": history, "warmup_through": through}

    def require_coverage(self, start: pd.Timestamp, end: pd.Timestamp) -> None:
        """No silent truncation. Intervening holidays follow the panel."""
        frame = self.full_frames[self.symbols[0]]
        assert frame is not None
        if (
            start < frame.index[0]
            or end > frame.index[-1]
            or frame.loc[start:end].empty
        ):
            raise ValueError(
                "Requested dates extend beyond the observed daily panel or have no closes."
            )

    def warmup(
        self, start_date: pd.Timestamp, end_date: pd.Timestamp
    ) -> tuple[Dict[str, List[float]], int | None]:
        """Return aligned histories and actual last close without changing the window."""
        history: Dict[str, List[float]] = {}
        last = None
        for name, frame in self.full_frames.items():
            assert frame is not None  # checked when loading the panel
            closes = frame.loc[start_date:end_date, "close"]
            history[name] = closes.to_numpy(dtype=float).tolist()
            if not closes.empty:
                last = int(closes.index[-1].value)
        return history, last


class _SymbolState:
    __slots__ = ("timestamps", "prices", "position", "last_ts", "last_price")

    def __init__(self, timestamps: np.ndarray, prices: np.ndarray):
        self.timestamps = timestamps
        self.prices = prices
        self.position = 0
        self.last_ts: Optional[int] = None
        self.last_price: Optional[float] = None

    def _advance(self, ts_int: int) -> None:
        size = self.timestamps.shape[0]
        while self.position < size and int(self.timestamps[self.position]) <= ts_int:
            current_ts = int(self.timestamps[self.position])
            current_price = float(self.prices[self.position])
            self.last_ts = current_ts
            self.last_price = current_price
            self.position += 1

    def price_at(self, ts_int: int, mode: str) -> Optional[float]:
        self._advance(ts_int)
        if mode == "exact":
            if self.last_ts == ts_int:
                return self.last_price
            return None
        return self.last_price
