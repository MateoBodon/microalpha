"""Offline negative controls for the public market-case verifier."""

from __future__ import annotations

import csv
import hashlib
import json
import tempfile
from datetime import date, timedelta
from pathlib import Path

from .artifact_verify import verify_artifact_dir
from .market_case import run_market_case, validate_market_case_artifacts


def synthetic_factors(output: Path) -> None:
    """Write deterministic decimal returns over two calibration and two test years."""
    with output.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["date", "Mkt_RF", "RF"])
        for i in range(1461):
            day = date(2015, 1, 1) + timedelta(days=i)
            if day.weekday() < 5:
                writer.writerow(
                    [
                        day,
                        ((31 * i * i + 37 * i) % 277 - 139) / 10000,
                        (i // 100 + 1) * 1e-5,
                    ]
                )


def challenge() -> dict[str, object]:
    """Model a faulty generator, not just post-generation byte corruption."""
    faults = {
        "executed_weight": 1.41,
        "decision_weight": 0.5,
        "realized_vol_at_decision": 0.25,
        "signal_available_date": "2010-01-01",
        "commission": 0,
        "total_cost": None,
        "stressed_return_5x_cost": 0,
        "market": 0,
        "static_risk_matched": 0,
        "mkt_rf": 0.03,
        "rf": 0.01,
        "net_return": 0,
        "turnover": 0.0,
        "participation": 0.0,
        "impact": 0.02,
        "half_spread": 0.01,
    }
    with tempfile.TemporaryDirectory() as temp:
        source = Path(temp) / "synthetic.csv"
        root = Path(temp) / "case"
        synthetic_factors(source)
        run_market_case(root, input_path=source)
        clean = verify_artifact_dir(root, input_path=source)
        ledger = root / "daily.csv"
        receipt = root / "receipt.json"
        record = json.loads(receipt.read_bytes())
        with ledger.open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        row = rows[44].copy()
        original_rejections = []
        new_rejections = []
        for field, value in faults.items():
            rows[44] = {**row, field: "" if value is None else str(value)}
            with ledger.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(row))
                writer.writeheader()
                writer.writerows(rows)
            record["artifacts"]["daily.csv"] = hashlib.sha256(
                ledger.read_bytes()
            ).hexdigest()
            receipt.write_text(json.dumps(record), encoding="utf-8")
            try:
                validate_market_case_artifacts(root)
            except ValueError:
                original_rejections.append(field)
            try:
                verify_artifact_dir(root)
            except ValueError as exc:
                if not str(exc).startswith("market replay:"):
                    raise
                new_rejections.append(field)
        if set(new_rejections) != set(faults):
            raise RuntimeError(
                f"missed faults: {sorted(set(faults) - set(new_rejections))}"
            )
        return {
            "fixture": "synthetic_weekdays_2015_2018",
            "clean_source_replay": clean["status"],
            "observations": len(rows),
            "faults": len(faults),
            "v1_validator_rejections": len(original_rejections),
            "public_verifier_rejections": len(new_rejections),
            "rejected_fields": new_rejections,
        }
