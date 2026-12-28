"""Synthetic report checks. No market or provider inputs."""

import csv
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from microalpha import cli
from microalpha.reporting.linked import BASIS, linked_manifest, render_linked


def fixture(root: Path) -> None:
    def save(name, body):
        (root / name).write_text(json.dumps(body), encoding="utf-8")

    save("manifest.json", {"walkforward": {"aggregate_basis": BASIS}})
    save("integrity.json", {"ok": True})
    # Distractors from a prior report must not be reused.
    save("metrics.json", {"reality_check_p_value": 0.001, "max_drawdown": 0.99})
    save("bootstrap.json", [111, 222])
    save("cost_sensitivity.json", {"grid": [{"mar": 999}]})
    cases = [[90.0, 99.0, 120.0], [99.0, 110.0, 105.0]]
    rows, folds, fills = [], [], []
    level = 100.0
    for number, marks in enumerate(cases):
        prior = 100.0
        opening = level
        for j, local in enumerate(marks):
            ts = 1735776000000000000 + [0, 1, 4, 5, 6, 7][len(rows)] * 86400000000000
            if j == 0:
                first = ts
                fills.append(dict(timestamp=ts, qty=2, price=30.0, commission=1.0))
            level = opening * local / 100
            rows.append(
                dict(
                    timestamp=ts,
                    fold_id=number,
                    opening_cash=100.0,
                    local_equity=local,
                    equity=level,
                    returns=local / prior - 1,
                    exposure=(local - 39.0) / local,
                    gross_exposure=(local - 39.0) / local,
                )
            )
            prior = local
        folds.append(
            dict(
                fold_id=number,
                link=dict(
                    opening_cash=100.0,
                    linked_opening=opening,
                    linked_close=level,
                    local_close=prior,
                    observations=3,
                    trades=1,
                    first_timestamp=first,
                    last_timestamp=ts,
                ),
            )
        )
    save("folds.json", folds)
    (root / "trades.jsonl").write_text("".join(json.dumps(f) + "\n" for f in fills))
    with (root / "equity_curve.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


class LinkedReportTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        fixture(self.root)

    def render(self):
        return render_linked(
            self.root,
            linked_manifest(self.root),
            summary=self.root / "report.md",
            image=self.root / "wealth.png",
        )

    def test_module_reports_the_opening_loss_and_joins_independent_accounts(self):
        run = subprocess.run(
            [
                sys.executable,
                "-m",
                "microalpha",
                "report",
                "--artifact-dir",
                str(self.root),
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        payload = json.loads(run.stdout)
        self.assertEqual(payload["aggregate_basis"], BASIS)
        self.assertNotIn("bootstrap_hist_path", payload)
        image = Path(payload["equity_curve_path"])
        self.assertTrue(image.read_bytes().startswith(b"\x89PNG"))
        text = Path(payload["summary_path"]).read_text(encoding="utf-8")
        for expected in (
            "**126.00**",
            "**10.00%**",
            "120.00 to 118.80",
            "$2.00 in commissions",
            image.name,
        ):
            self.assertIn(expected, text)
        for wrong in ("Sharpe", "0.001", "99.00%", "999.00", "Baselines"):
            self.assertNotIn(wrong, text)
        self.assertFalse((self.root / "baselines.csv").exists())
        self.assertFalse((self.root / "metadata_coverage.json").exists())

    def test_unmarked_ledger_and_bad_links_do_not_fall_through(self):
        path = self.root / "folds.json"
        folds = json.loads(path.read_text())
        folds[1]["link"]["linked_opening"] = 100
        path.write_text(json.dumps(folds))
        with self.assertRaisesRegex(ValueError, "endpoints"):
            self.render()
        (self.root / "manifest.json").unlink()
        with self.assertRaisesRegex(ValueError, "basis"):
            linked_manifest(self.root)

    def test_no_missing_or_misplaced_fills(self):
        p = self.root / "trades.jsonl"
        rows = p.read_text().splitlines()
        p.write_text(rows[0])
        with self.assertRaisesRegex(ValueError, "fills"):
            self.render()
        row = json.loads(rows[1])
        row["timestamp"] += 1
        p.write_text(rows[0] + "\n" + json.dumps(row))
        with self.assertRaisesRegex(ValueError, "timestamp"):
            self.render()

    def test_refuse_invalid_run_and_unsupported_pooled_histogram(self):
        (self.root / "integrity.json").write_text('{"ok": false}')
        with self.assertRaisesRegex(ValueError, "integrity"):
            self.render()
        argv = [
            "microalpha",
            "report",
            "--artifact-dir",
            str(self.root),
            "--bootstrap-out",
            "fake.png",
        ]
        with (
            patch.object(sys, "argv", argv),
            patch("sys.stderr"),
            self.assertRaises(SystemExit),
        ):
            cli.main()
        self.assertFalse((self.root / "fake.png").exists())

    def test_single_account_rejects_a_pending_or_invalid_manifest(self):
        (self.root / "equity_curve.csv").write_text(
            "timestamp,equity,returns\n1,100,0\n"
        )
        (self.root / "manifest.json").write_text('{"run_invalid":true}')
        argv = ["microalpha", "report", "--artifact-dir", str(self.root)]
        with (
            patch.object(sys, "argv", argv),
            patch("sys.stderr"),
            patch.object(cli, "render_tearsheet") as render,
            self.assertRaises(SystemExit),
        ):
            cli.main()
        render.assert_not_called()
        self.assertFalse((self.root / "summary.md").exists())

    def test_training_draws_never_enter_a_pooled_chart_or_summary(self):
        with self.assertRaisesRegex(ValueError, "separately funded"):
            cli.render_tearsheet(
                self.root / "equity_curve.csv",
                self.root / "bootstrap.json",
                self.root / "equity.png",
            )
        with self.assertRaisesRegex(ValueError, "separately funded"):
            cli.generate_summary(self.root)
        self.assertFalse((self.root / "summary.md").exists())

    def test_ordinary_run_preserves_the_existing_route(self):
        (self.root / "equity_curve.csv").write_text(
            "timestamp,equity,returns\n1,100,0\n"
        )
        (self.root / "manifest.json").write_text("{}")
        argv = ["microalpha", "report", "--artifact-dir", str(self.root)]
        with (
            patch.object(sys, "argv", argv),
            patch.object(
                cli, "render_tearsheet", side_effect=RuntimeError("legacy")
            ) as old,
        ):
            with self.assertRaisesRegex(RuntimeError, "legacy"):
                cli.main()
            old.assert_called_once()

    def test_dollar_totals_require_matching_fills(self):
        path = self.root / "metrics.json"
        for field in ["total_turnover", "commission_total", "num_trades"]:
            with self.subTest(field=field):
                path.write_text(json.dumps({field: 8888}))
                with self.assertRaisesRegex(ValueError, field):
                    self.render()

    def test_inconsistent_first_return_fails(self):
        path = self.root / "equity_curve.csv"
        with path.open() as f:
            rows = list(csv.DictReader(f))
        rows[0]["returns"] = "0"
        with path.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        with self.assertRaisesRegex(ValueError, "local returns"):
            self.render()

    def test_unsafe_settings_and_custom_paths(self):
        manifest = {"walkforward": {"aggregate_basis": BASIS}, "unsafe_execution": True}
        report = render_linked(
            self.root,
            manifest,
            summary=self.root / "narrative" / "summary.md",
            image=self.root / "image folder",
            title="Example only",
        )
        text = Path(report["summary_path"]).read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# Example only"))
        self.assertIn("Unsafe execution settings", text)
        self.assertIn("../image%20folder/linked_wealth.png", text)
        self.assertIn("90.00 on 2025-01-02", text)

    def test_execution_costs_must_match_the_test_accounts(self):
        evidence = {
            "ok": True,
            "checks": [
                {
                    "phase": "test",
                    "fold": i,
                    "ok": True,
                    "details": {
                        "borrow_cost_total": 3.0,
                        "slippage_total": 0.0,
                        "commission_total": 1,
                        "turnover": 60,
                        "num_trades": 1,
                    },
                }
                for i in range(2)
            ],
        }
        evidence["checks"].append(
            {"phase": "holdout", "ok": True, "details": {"borrow_cost_total": 999}}
        )
        (self.root / "integrity.json").write_text(json.dumps(evidence))
        path = self.root / "metrics.json"
        metrics = {
            "commission_total": 2.0,
            "borrow_cost_total": 6.0,
            "slippage_total": 0.0,
        }
        path.write_text(json.dumps(metrics))
        self.assertIn(
            "$6.00 in borrowing charges",
            Path(self.render()["summary_path"]).read_text(),
        )
        for field in ("borrow_cost_total", "slippage_total"):
            path.write_text(json.dumps({**metrics, field: 9.0}))
            with self.assertRaisesRegex(ValueError, field):
                self.render()

    def test_missing_integrity_receipt_prevents_strict_report(self):
        f = self.root / "manifest.json"
        manifest = json.loads(f.read_text())
        manifest["walkforward"]["strict_daily"] = True
        f.write_text(json.dumps(manifest))
        (self.root / "integrity.json").unlink()
        with self.assertRaisesRegex(ValueError, "integrity"):
            self.render()
