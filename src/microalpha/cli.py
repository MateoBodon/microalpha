"""Command line entrypoints for microalpha."""

from __future__ import annotations

import argparse
import importlib.metadata as md
import json
import platform
import sys
import time
from pathlib import Path

from microalpha.reporting.robustness import write_robustness_artifacts
from microalpha.reporting.summary import generate_summary
from microalpha.reporting.tearsheet import (
    DEFAULT_BOOTSTRAP_NAME,
    DEFAULT_EQUITY_NAME,
    render_tearsheet,
)

from .artifact_verify import verify_artifact_dir
from .audit_lab import DEFAULT_SEED, run_audit_lab
from .market_case import DEFAULT_INPUT as DEFAULT_MARKET_INPUT, run_market_case
from .runner import run_from_config
from .walkforward import run_walk_forward


def main() -> None:
    parser = argparse.ArgumentParser(prog="microalpha")
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {_resolve_version()}"
    )
    subparsers = parser.add_subparsers(dest="cmd", required=True)

    run_parser = subparsers.add_parser("run")
    run_parser.add_argument("-c", "--config", required=True)
    run_parser.add_argument(
        "--out",
        dest="outdir",
        default=None,
        help="Override artifacts output directory root",
    )
    run_parser.add_argument(
        "--profile",
        action="store_true",
        help="Enable cProfile and write to <artifacts_dir>/profile.pstats",
    )

    wfv_parser = subparsers.add_parser("wfv")
    wfv_parser.add_argument("-c", "--config", required=True)
    wfv_parser.add_argument(
        "--out",
        dest="outdir",
        default=None,
        help="Override artifacts output directory root",
    )
    wfv_parser.add_argument(
        "--profile",
        action="store_true",
        help="Enable cProfile and write to <artifacts_dir>/profile.pstats",
    )
    wfv_parser.add_argument(
        "--reality-check-method",
        choices=["stationary", "circular", "iid"],
        help="Bootstrap method for walk-forward reality check",
    )
    wfv_parser.add_argument(
        "--reality-check-block-len",
        type=int,
        dest="reality_check_block_len",
        help="Override block length for walk-forward bootstrap (default Politis-White)",
    )

    report_parser = subparsers.add_parser("report")
    report_parser.add_argument(
        "--artifact-dir",
        required=True,
        help="Existing artifact directory produced by a run or walk-forward job.",
    )
    report_parser.add_argument(
        "--summary-out",
        default=None,
        help="Defaults to summary.md (linked runs use linked_report.md) inside the run.",
    )
    report_parser.add_argument(
        "--tearsheet-out",
        default=None,
        help=(
            "PNG output path for the equity curve plot "
            f"(default: <artifact>/{DEFAULT_EQUITY_NAME}, linked runs use linked_wealth.png)."
        ),
    )
    report_parser.add_argument(
        "--bootstrap-out",
        default=None,
        help=(
            "PNG output for the bootstrap histogram on unlinked runs only "
            f"(default: <artifact>/{DEFAULT_BOOTSTRAP_NAME})."
        ),
    )
    report_parser.add_argument(
        "--title",
        default=None,
        help="Optional title override for both summary and plot.",
    )
    report_parser.add_argument(
        "--top-exposures",
        type=int,
        default=8,
        help="Number of exposures to display in the summary table (default: 8).",
    )

    subparsers.add_parser("info")

    audit_parser = subparsers.add_parser(
        "audit-demo",
        help="Generate the deterministic synthetic correctness showcase.",
    )
    audit_parser.add_argument(
        "--out",
        dest="outdir",
        default="docs/assets/audit_lab",
        help="Output directory (default: docs/assets/audit_lab).",
    )
    audit_parser.add_argument("--seed", type=int, default=DEFAULT_SEED)

    market_parser = subparsers.add_parser(
        "market-demo",
        help="Generate the deterministic real-data market-risk case study.",
    )
    market_parser.add_argument(
        "--out",
        dest="outdir",
        default="docs/assets/market_case",
        help="Output directory (default: docs/assets/market_case).",
    )
    market_parser.add_argument(
        "--input",
        dest="input_path",
        default=str(DEFAULT_MARKET_INPUT),
        help="Tracked factor snapshot used by the case study.",
    )
    market_parser.add_argument("--seed", type=int, default=DEFAULT_SEED)

    verify_parser = subparsers.add_parser(
        "verify", help="Check file hashes and replay recognized market ledgers."
    )
    verify_parser.add_argument("artifact_dir")
    verify_parser.add_argument(
        "--require-market",
        action="store_true",
        help="Require a market ledger replay. A hash-only check will not suffice.",
    )
    verify_parser.add_argument(
        "--input",
        dest="input_path",
        help="Replay the market case from a trusted factor CSV, including calibration.",
    )
    verify_parser.add_argument(
        "--resample-seed",
        type=int,
        help="Recompute both v1 bootstrap summaries under this seed. Requires --input.",
    )
    replay_parser = subparsers.add_parser(
        "replay-test", help="Challenge the market verifier on a synthetic ledger."
    )
    replay_parser.add_argument(
        "--details",
        action="store_true",
        help="Include the synthetic rows, each edit and the first disagreement.",
    )

    args = parser.parse_args()

    if args.cmd == "info":
        print(json.dumps(_build_info(), indent=2))
        return

    if args.cmd == "audit-demo":
        print(json.dumps(run_audit_lab(args.outdir, seed=args.seed), indent=2))
        return

    if args.cmd == "market-demo":
        print(
            json.dumps(
                run_market_case(
                    args.outdir, input_path=args.input_path, seed=args.seed
                ),
                indent=2,
            )
        )
        return

    if args.cmd == "replay-test":
        from .replay_challenge import challenge

        print(json.dumps(challenge(details=args.details), indent=2))
        return

    if args.cmd == "verify":
        try:
            report = verify_artifact_dir(
                args.artifact_dir,
                input_path=args.input_path,
                require_market=args.require_market,
                resample_seed=args.resample_seed,
            )
        except (
            OSError,
            ValueError,
            KeyError,
            TypeError,
            IndexError,
            OverflowError,
        ) as exc:
            parser.error(f"verification failed: {exc}")
        print(json.dumps(report, indent=2, allow_nan=False))
        return

    t0 = time.time()

    if args.cmd == "run":
        if getattr(args, "profile", False):
            import os as _os

            _os.environ["MICROALPHA_PROFILE"] = "1"
        if args.outdir:
            manifest = run_from_config(args.config, override_artifacts_dir=args.outdir)
        else:
            manifest = run_from_config(args.config)
    elif args.cmd == "wfv":
        if getattr(args, "profile", False):
            import os as _os

            _os.environ["MICROALPHA_PROFILE"] = "1"
        run_kwargs = {
            "reality_check_method": getattr(args, "reality_check_method", None),
            "reality_check_block_len": getattr(args, "reality_check_block_len", None),
        }
        if args.outdir:
            manifest = run_walk_forward(
                args.config, override_artifacts_dir=args.outdir, **run_kwargs
            )
        else:
            manifest = run_walk_forward(args.config, **run_kwargs)
    elif args.cmd == "report":
        artifact_dir = Path(args.artifact_dir).resolve()
        if not artifact_dir.exists():
            raise SystemExit(f"Artifact directory not found: {artifact_dir}")

        metrics_path = artifact_dir / "metrics.json"
        bootstrap_path = artifact_dir / "bootstrap.json"
        equity_csv = artifact_dir / "equity_curve.csv"
        if not equity_csv.exists():
            raise SystemExit("Artifact directory missing equity_curve.csv")

        from .manifest import ManifestLoadError
        from .reporting.daily_controls import daily_comparison
        from .reporting.linked import linked_manifest, render_linked

        try:
            linked = linked_manifest(artifact_dir)
            if linked is not None:
                if args.bootstrap_out is not None:
                    parser.error("Linked folds have no pooled bootstrap histogram.")
                linked_result = render_linked(
                    artifact_dir,
                    linked,
                    summary=Path(args.summary_out or artifact_dir / "linked_report.md"),
                    image=Path(
                        args.tearsheet_out or artifact_dir / "linked_wealth.png"
                    ),
                    title=args.title,
                )
                print(
                    json.dumps(
                        {
                            **linked_result,
                            "runtime_sec": round(time.time() - t0, 3),
                            "version": _resolve_version(),
                        },
                        indent=2,
                    )
                )
                return
            # Reject a missing or mismatched comparison before writing any plots.
            daily_comparison(artifact_dir)
        except (KeyError, TypeError, ValueError, OSError, ManifestLoadError) as exc:
            parser.error(f"report failed: {exc}")

        equity_plot_path = (
            Path(args.tearsheet_out).resolve()
            if args.tearsheet_out
            else (artifact_dir / DEFAULT_EQUITY_NAME)
        )
        bootstrap_plot_path = (
            Path(args.bootstrap_out).resolve()
            if args.bootstrap_out
            else (
                (
                    equity_plot_path.parent
                    if equity_plot_path.suffix
                    else equity_plot_path
                )
                / DEFAULT_BOOTSTRAP_NAME
            )
        )

        outputs = render_tearsheet(
            equity_csv=equity_csv,
            bootstrap_json=bootstrap_path if bootstrap_path.exists() else None,
            output_path=equity_plot_path,
            bootstrap_output=bootstrap_plot_path,
            metrics_path=metrics_path if metrics_path.exists() else None,
            title=args.title,
        )

        default_factor_csv = Path("data/factors/ff3_sample.csv")
        factor_csv_arg: Path | None = None
        if default_factor_csv.exists() and "sample_wfv" in str(artifact_dir):
            factor_csv_arg = default_factor_csv

        robustness = write_robustness_artifacts(artifact_dir)
        summary_path = generate_summary(
            artifact_dir=artifact_dir,
            output_path=args.summary_out or artifact_dir / "summary.md",
            title=args.title,
            top_exposures=args.top_exposures,
            equity_image=outputs.get("equity_curve"),
            bootstrap_image=outputs.get("bootstrap_hist"),
            factor_csv=factor_csv_arg,
        )

        manifest = {
            "artifact_dir": str(artifact_dir),
            "summary_path": str(summary_path.resolve()),
            "equity_curve_path": str(outputs["equity_curve"]),
            "bootstrap_hist_path": str(outputs["bootstrap_hist"]),
            "cost_sensitivity_path": str(robustness.cost_sensitivity),
            "metadata_coverage_path": str(robustness.metadata_coverage),
        }
    else:
        raise SystemExit(f"Unknown command: {args.cmd}")

    manifest["runtime_sec"] = round(time.time() - t0, 3)
    manifest["version"] = _resolve_version()

    print(json.dumps(manifest, indent=2))


def _build_info() -> dict[str, str]:
    info = {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "microalpha": _resolve_version(),
        "executable": sys.executable,
    }
    return info


def _resolve_version() -> str:
    try:
        return md.version("microalpha")
    except md.PackageNotFoundError:
        return "unknown"


if __name__ == "__main__":
    main()
