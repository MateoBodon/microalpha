"""Utility helpers for symbol-level market metadata."""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, Mapping, Optional

import pandas as pd

__all__ = ["SymbolMeta", "load_symbol_meta", "merge_symbol_meta"]


@dataclass(frozen=True)
class SymbolMeta:
    """Snapshot of per-symbol liquidity and financing characteristics."""

    adv: float | None = None
    spread_bps: float | None = None
    borrow_fee_annual_bps: float | None = None
    volatility_bps: float | None = None

    def with_overrides(
        self,
        *,
        adv: float | None = None,
        spread_bps: float | None = None,
        borrow_fee_annual_bps: float | None = None,
        volatility_bps: float | None = None,
    ) -> "SymbolMeta":
        """Return a copy of the metadata with the provided overrides."""

        return SymbolMeta(
            adv=adv if adv is not None else self.adv,
            spread_bps=spread_bps if spread_bps is not None else self.spread_bps,
            borrow_fee_annual_bps=(
                borrow_fee_annual_bps
                if borrow_fee_annual_bps is not None
                else self.borrow_fee_annual_bps
            ),
            volatility_bps=(
                volatility_bps if volatility_bps is not None else self.volatility_bps
            ),
        )


def _fixed_costs(path: Path, names: Iterable[str]) -> Dict[str, SymbolMeta]:
    """One ex-ante row per name. Never select the last row of a time series."""
    columns = {"symbol", "adv", "spread_bps", "borrow_fee_annual_bps"}
    expected = set(names)
    metadata: Dict[str, SymbolMeta] = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        fields = reader.fieldnames or []
        if len(set(fields)) != len(fields) or set(fields) not in (
            columns,
            columns | {"volatility_bps"},
        ):
            raise ValueError(
                "Fixed metadata needs symbol, adv, spread_bps, borrow_fee_annual_bps and optional volatility_bps only."
            )
        for row in reader:
            if None in row or None in row.values():
                raise ValueError("Malformed cost row.")
            symbol = row.pop("symbol").strip().upper()
            if symbol not in expected or symbol in metadata:
                raise ValueError("Use exactly one fixed cost row per daily symbol.")
            values = {k: float(v) for k, v in row.items()}
            if any(
                not math.isfinite(v)
                or v < 0
                or (v == 0 and k != "borrow_fee_annual_bps")
                for k, v in values.items()
            ):
                raise ValueError("Invalid fixed cost inputs.")
            metadata[symbol] = SymbolMeta(**values)
    if set(metadata) != expected:
        raise ValueError("Missing fixed costs for daily symbols.")
    return metadata


def load_symbol_meta(
    path: str | Path, *, required_symbols: Iterable[str] | None = None
) -> Dict[str, SymbolMeta]:
    """Load symbol metadata from a CSV file.

    Expected columns::

        symbol, adv, borrow_fee_annual_bps, spread_bps [, volatility_bps]

    With required_symbols, use exactly one fixed, complete row per name.
    Legacy callers ignore extra columns and allow missing inputs.
    Symbols are upper-cased to ensure consistency with the rest of the engine.
    """

    csv_path = Path(path).expanduser().resolve()
    if not csv_path.exists():
        raise FileNotFoundError(f"Symbol metadata CSV not found: {csv_path}")

    if required_symbols is not None:
        return _fixed_costs(csv_path, required_symbols)
    frame = pd.read_csv(csv_path)
    if "symbol" not in frame.columns:
        raise ValueError("Symbol metadata CSV must include a 'symbol' column.")

    metadata: Dict[str, SymbolMeta] = {}
    for row in frame.itertuples(index=False):
        symbol = str(row.symbol).upper()
        adv = getattr(row, "adv", None)
        spread_bps = getattr(row, "spread_bps", None)
        borrow_fee = getattr(row, "borrow_fee_annual_bps", None)
        vol_bps = getattr(row, "volatility_bps", None)
        metadata[symbol] = SymbolMeta(
            adv=_coerce_float_or_none(adv),
            spread_bps=_coerce_float_or_none(spread_bps),
            borrow_fee_annual_bps=_coerce_float_or_none(borrow_fee),
            volatility_bps=_coerce_float_or_none(vol_bps),
        )
    return metadata


def merge_symbol_meta(
    *collections: Mapping[str, SymbolMeta] | Iterable[tuple[str, SymbolMeta]]
) -> Dict[str, SymbolMeta]:
    """Merge multiple symbol metadata mappings."""

    merged: Dict[str, SymbolMeta] = {}
    for collection in collections:
        items: Iterable[tuple[str, SymbolMeta]]
        if isinstance(collection, Mapping):
            items = collection.items()
        else:
            items = collection
        for symbol, meta in items:
            merged[symbol.upper()] = meta
    return merged


def _coerce_float_or_none(value: str | float | None) -> Optional[float]:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
