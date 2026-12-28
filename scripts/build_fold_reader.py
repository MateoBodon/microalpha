"""Run both synthetic examples, check the ledgers and write a portable reader.

From the repository root with Microalpha installed:
    python scripts/build_fold_reader.py --out artifacts/_local/rolling

Each call writes a fresh directory. Existing results are never replaced.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

import numpy as np

if __package__:
    from .audit_sample_folds import GRID, ROOT, need, table, verify
else:
    from audit_sample_folds import GRID, ROOT, need, table, verify

SOURCE = ROOT / "configs/wfv_flagship_sample.yaml"


def run_cli(*args: str | Path) -> dict:
    proc = subprocess.run(
        [sys.executable, "-m", "microalpha", *args],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


def experiment(folder: Path) -> dict[str, Path]:
    source = SOURCE.read_text(encoding="utf-8")
    need(
        source.count('limit_mode: "ioc"') == 1, "expected the original order rule once"
    )
    market = folder / "market.yaml"
    market.write_text(
        source.replace('limit_mode: "ioc"', 'limit_mode: "market"'), encoding="utf-8"
    )
    result = {}
    for mode, cfg in (("ioc", SOURCE), ("market", market)):
        job = run_cli("wfv", "--config", cfg, "--out", folder / mode)
        run = Path(job["artifacts_dir"])
        need(
            run.resolve().parent == (folder / mode).resolve(), "unexpected run location"
        )
        run_cli("report", "--artifact-dir", run)
        result[mode] = run
    return result


def check_draws(folder: Path) -> dict:
    """Replay the ordered training maxima after verify() checks the panel.

    The sample restarts seed 321 at each fold. Count sampled dates rather
    than assembling the engine's resampled paths. All four alternatives
    share the same counts on one draw.
    """
    rng = np.random.Generator(np.random.PCG64(321))
    n, trials = 136, 800
    weights = np.zeros((trials, n), dtype=np.int32)
    for counts in weights:
        index = int(rng.integers(n))
        for _ in range(n):
            counts[index] += 1
            # The sampler consumes this variate on the final day too.
            index = int(rng.integers(n)) if rng.uniform() < 1 / 20 else (index + 1) % n
    blocks = json.loads((folder / "bootstrap.json").read_text(encoding="utf-8"))
    observed = np.asarray(blocks, dtype=float)
    need(
        observed.shape == (7 * trials,) and bool(np.isfinite(observed).all()),
        "invalid draws",
    )
    panel = {(i, model): [] for i in range(7) for model in GRID}
    for row in table(folder / "grid_returns.csv"):
        panel[int(row["fold"]), row["model"]].append(float(row["value"]))
    largest = 0.0
    for i in range(7):
        returns = np.array([panel[i, model] for model in GRID]).T
        need(returns.shape == (n, 4), "a training column is missing")
        deltas = returns - returns.mean(axis=0)
        totals = weights @ deltas
        variance = ((weights @ (deltas * deltas)) - totals * totals / n) / (n - 1)
        need(bool((variance > 0).all()), "unexpected constant resample")
        stats = totals / np.sqrt(variance * n)
        maxima = np.maximum(0, stats.max(axis=1))
        errors = np.abs(maxima - observed[i * trials : (i + 1) * trials])
        need(bool((errors <= 1e-10).all()), f"training maxima differ in window {i+1}")
        largest = max(largest, float(errors.max()))
    return {"checked_training_draws": len(blocks), "largest_draw_error": largest}


def money(amount):
    return "$" + format(amount, ",.2f")


def render(ioc: dict, market: dict) -> str:
    """Only dates and numbers from the audited example enter the template."""
    a, b = ioc["summary"], market["summary"]
    need((a["mode"], b["mode"]) == ("ioc", "market"), "wrong comparison")
    need(
        a["slippage_total"] == 0
        and a["extra_cost_fixed_fills"] > 0
        and b["slippage_total"] > 0,
        "the example depends on the stated price-cap behavior",
    )
    need(
        a["fills"] == b["fills"] == 130 and a["sessions"] == b["sessions"] == 315,
        "sample changed",
    )
    data = []
    moments = []
    receipts = []
    for i, (left, right) in enumerate(zip(ioc["daily"], market["daily"], strict=True)):
        d = left["date"]
        need(
            d == right["date"] and left["fold"] == right["fold"] == i // 45,
            "session mismatch",
        )
        data.append(
            [
                d,
                round(float(left["local"]), 2),
                round(float(left["index"]), 6),
                round(float(left["fixed_fills_index"]), 6),
                round(float(right["index"]), 6),
            ]
        )
        if i % 45 == 0:
            need(
                left["local"] == 1_000_000
                and left["return"] == 0
                and not left["fills"],
                "unexpected opening trade",
            )
    for first, second in zip(ioc["folds"], market["folds"], strict=True):
        need(
            (first["skip"], first["top"]) == (second["skip"], second["top"]),
            "selection differs",
        )
        for row in first["decisions"]:
            need(
                row["universe"] < row["decision"] < row["sessions"][0],
                "unexpected chronology",
            )
            moments.append(
                [row["universe"], row["previous"], row["decision"], *row["sessions"]]
            )
        balance = first["local"]
        end = date.fromisoformat(first["end"])
        receipts.append(
            f'<tr><th scope="row">{end:%d %b %y}</th>'
            f"<td>{money(balance)}</td><td>{balance/1_000_000-1:+.2%}</td>"
            f'<td>{first["close_index"]:.2f}</td></tr>'
        )
    need(
        len(moments) == 14 and sum(m[0] == "2020-12-31" for m in moments) == 9,
        "snapshot history changed",
    )
    prior = ioc["folds"][1]
    need(
        prior["end"] == "2020-11-12"
        and prior["local"] < 1_000_000
        and data[90][0] == "2020-11-13",
        "the opening example no longer describes the data",
    )
    values = {
        "balance": money(prior["local"]),
        "jump": f'{1_000_000/prior["local"]-1:+.2%}',
        "date_index": f'{prior["close_index"]:.2f}',
        "result": f'{a["index"]:.2f}',
        "fixed": f'{a["fixed_fills_index"]:.2f}',
        "market": f'{b["index"]:.2f}',
        "commission": money(a["commission_total"]),
        "borrow": money(a["borrow_cost_total"]),
        "repriced": money(a["extra_cost_fixed_fills"]),
        "impact": money(b["slippage_total"]),
        "rerun_borrow": money(b["borrow_cost_total"]),
        "rerun_commission": money(b["commission_total"]),
        "table": "\n".join(receipts),
        "events": json.dumps(moments, separators=(",", ":")),
        "series": json.dumps(data, separators=(",", ":"), allow_nan=False),
    }
    template = Path(__file__).with_name("fold_reader.html").read_text(encoding="utf-8")
    for name, value in values.items():
        token = "{{" + name + "}}"
        need(token in template, f"missing field {name}")
        template = template.replace(token, value)
    need("{{" not in template, "unfinished reader")
    return template


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("artifacts/_local/rolling"))
    parser.add_argument(
        "--ioc", type=Path, help="reuse one complete IOC run with --market"
    )
    parser.add_argument(
        "--market", type=Path, help="reuse one complete market run with --ioc"
    )
    args = parser.parse_args()
    if bool(args.ioc) != bool(args.market):
        parser.error("Provide both existing directories or neither.")
    args.out.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(dir=args.out.resolve(), prefix="folds-"))
    paths = {"ioc": args.ioc, "market": args.market} if args.ioc else experiment(folder)
    audited = {mode: verify(path, mode) for mode, path in paths.items()}
    for mode, path in paths.items():
        audited[mode]["summary"].update(check_draws(path))
    page = render(**audited)
    result = {
        mode: {"run": str(paths[mode]), **audit["summary"]}
        for mode, audit in audited.items()
    }
    result["reader"] = str(folder / "folds.html")
    text = json.dumps(result, indent=2, default=float, allow_nan=False)
    (folder / "folds.html").write_text(page, encoding="utf-8")
    (folder / "summary.json").write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
