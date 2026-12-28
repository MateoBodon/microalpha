# Examples

Run these commands from the repository root with this checkout installed
in a fresh Python 3.10–3.13 environment. They use the published report
and synthetic fixtures. The examples below write to `artifacts/_local/`.

## Challenge the verifier

```bash
python -m microalpha replay-test
python -m microalpha verify docs/assets/market_case --require-market
```

The first command generates a clean ledger, then alters one field at a
time and updates the file hash. Look for 16 rejections by the replay
and zero by the original validator. The second command checks the
published ledger. Look for `verification_scope` equal to `market_replay`.
Without a source CSV, `source_replayed` is false.

## Generate a synthetic receipt

```bash
python -m microalpha audit-demo --out artifacts/_local/audit
python -m microalpha verify artifacts/_local/audit
```

[Audit Lab](audit-lab.md) writes directly into `artifacts/_local/audit`. Its
verification scope is `receipt_hashes_only`. To inspect the experiments,
read the results from `audit-demo`. The hash check alone cannot tell
whether the experiment used the right decision time.

## Run the sample portfolio

```bash
make sample
make report
```

Open `summary.md` in the new directory under `artifacts/_local/single`.
The whole account trades under a $1 million turnover limit. Watch what
happens after 2 July 2020, the date of the final fill.

[![The balance rose and then fell long after the last trade.](assets/last-fill.svg)](assets/last-fill.svg)

The account spends another 364 observations holding its positions.
Borrowing those shares costs far more than the commissions. The
[borrowing comparison](rolling-accounts.md#when-the-trades-stop) holds
the trades fixed to isolate the difference.

The upper panel of `equity_curve.png` adds two alternatives. Cash stays
at $1 million. The six-name index finishes at $960,075.84 before costs.
The account finishes between them. [See when the index buys](rolling-accounts.md#how-would-a-simpler-choice-have-done).

## Inspect fold boundaries

Use these commands to create a new rolling simulation with seven tests
and render it. Each test starts with fresh cash.

```bash
make wfv
make report-wfv
```

The report lives with the run under `artifacts/_local/folds`.
The two Make report targets choose the latest timestamped run name in
their respective folders. To report a particular run, pass its exact
directory to `python -m microalpha report --artifact-dir`.

Here is an independent calculation using just the equity file. The
first number on each line compares balances across accounts. The second
uses the opening cash in the new account.

```python
import csv
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

run = max(p for p in Path("artifacts/_local/folds").iterdir() if p.is_dir())
with (run / "equity_curve.csv").open() as f:
    rows = list(csv.DictReader(f))

linked = Decimal(100)
previous = None
for row in rows:
    local = Decimal(row["local_equity"])
    start = Decimal(row["opening_cash"])
    restart = previous is None or row["fold_id"] != previous["fold_id"]
    if not restart:
        start = Decimal(previous["local_equity"])
    earned = local / start - 1
    linked *= 1 + earned
    if restart and previous is not None:
        seconds = int(row["timestamp"]) // 1_000_000_000
        day = datetime.fromtimestamp(seconds, timezone.utc).date()
        apparent = local / Decimal(previous["local_equity"]) - 1
        print(day, f"{apparent:+.2%}", f"{earned:+.2%}")
    previous = row

print(f"Linked close {linked:.2f}")
```

The second restart prints `2020-11-13 +7.23% +0.00%`. The linked index
ends at 89.92. [Check the six dates](assets/folds.html) against your
output. For the market-order comparison, use the
[full reader build](rolling-accounts.md#run-it-locally).
