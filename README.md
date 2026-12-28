# Microalpha

[Find a bad trade](https://mateobodon.github.io/microalpha/assets/replay.html) ·
[Catch a cash reset](https://mateobodon.github.io/microalpha/assets/folds.html)

**Can a backtest pass every file check with the wrong trade?**

Thursday’s decision was to put 77.21% of the portfolio in the market on
Friday. Suppose a bug records 141% instead. That fits under the 150% limit.
The program writes the file and computes a perfectly good checksum for it.

Microalpha goes back one row. Friday’s exposure has to match Thursday’s
decision. This is one of 16 mistakes planted in a synthetic ledger. After
the file hashes were updated, the original validator accepted all 16.
The new replay caught every one and accepted the untouched report.

## Where did Friday’s gain come from?

On Thursday a simulated account closed at $932,556.45. Friday’s balance
was $1 million. No trade filled that day. A new test had started with
fresh cash, producing an apparent gain of 7.23%.

[![The same 315 observations show a gain of 2.31% if balances are joined directly and a loss of 10.08% when returns are linked.](docs/assets/fold-link.svg)](https://mateobodon.github.io/microalpha/assets/folds.html)

The upper chart restarts at 100 each time the simulator opens a new
account. Its endpoint reflects only the seventh test. The bottom line compounds each account’s
own returns. [Step across a boundary](https://mateobodon.github.io/microalpha/assets/folds.html)
or [audit the 130 fills](docs/rolling-accounts.md). All six securities
are synthetic.

## Try it in a fresh checkout

Use Python 3.10–3.13. The POSIX commands below use 3.12 and download just
the code, examples and reports needed here. The release labeled v0.3.0
predates the verifier. The package with the same name on PyPI is unrelated.

```bash
git clone https://github.com/MateoBodon/microalpha.git --filter=blob:none --no-checkout
cd microalpha
git sparse-checkout set src scripts tests docs/assets/market_case docs/assets/audit_lab configs data/sample
git checkout --detach 621d34b8607326e67466de60f88172ee02cb2535
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install .
python -m microalpha replay-test
python -m microalpha verify docs/assets/market_case --require-market
```

The first test generates synthetic daily returns in a temporary
directory. Look for `public_verifier_rejections` equal to 16. Open
[the saved trials](docs/assets/replay.html) in a browser for an offline
comparison, or add `--details` to print the numbers behind each one.

The last command checks the published market ledger. A successful result
reports `verification_scope` equal to `market_replay`. The program checks
each session’s arithmetic, five performance summaries and nine annual
periods. It can reconstruct 2,178 complete volatility windows from the
2,198 ledger rows. The first 20 need earlier returns.

To reproduce the cash example, run this from the same checkout.

```bash
python scripts/build_fold_reader.py
```

Open the printed `reader` path in a browser. The command runs the
simulator twice, checks the cash and inventory behind each balance,
rebuilds 11,200 training draws and writes an offline comparison.
See [how much the fill assumption mattered](docs/rolling-accounts.md#how-much-did-the-fill-assumption-matter).

## What changed when the strategy took less risk?

[Compare the drawdowns](https://mateobodon.com/work/microalpha) ·
[Read the market study](docs/market-case.md)

From January 2017 through September 2025, targeting 10% volatility cut the
worst drawdown by 18.91 percentage points. It also earned less than simply
holding the market. The static comparison fixes its market exposure using
data from the calibration period.

| Annualized unless noted | Target, after costs | Market | Static |
| --- | ---: | ---: | ---: |
| Compound return | 11.77% | 15.14% | 10.67% |
| Volatility | 11.37% | 19.25% | 12.03% |
| Original ratio against zero | 1.04 | 0.83 | 0.90 |
| **Sharpe over cash** | **0.83** | **0.71** | **0.71** |
| Worst drawdown over the sample | −15.31% | −34.22% | −22.38% |

Why do the last two Sharpe ratios agree? After cash is subtracted,
the static portfolio earns a fixed multiple of the market’s excess return.
That multiple cancels when the mean is divided by the standard deviation.

The target’s Sharpe advantage was 0.122. Its paired 95% interval ran from
−0.240 to +0.478 with 15-session blocks. Shorter and longer blocks also
put zero inside the interval. **This sample does not establish alpha.**

![All three paired intervals for the difference in excess Sharpe cross zero.](docs/assets/replay_intervals.svg)

## Can the original selection test be reproduced?

With the corresponding factor CSV available, run the stronger check.
If you have access to the reference snapshot, include `data/factors` at
the end of the **initial** sparse-checkout command, or supply the path to
your copy. Changing the sparse selection later can remove ignored output.
Keep a separate copy of any results you want to retain.

```bash
python -m microalpha verify docs/assets/market_case \
  --input data/factors/ff5_mom_daily.csv --resample-seed 20260715
```

The test asks whether any of four lookbacks beat the static portfolio in
mean return. The replay rebuilds the four candidates, checks **1,999
simulated maxima in order** and counts **932** that met or exceeded
the observed statistic. With the finite-sample adjustment,
`(932 + 1) / (1999 + 1) = 0.4665`. That p-value addresses a different
question from the Sharpe interval above.

The seed is the generator’s default. The receipt does not say which seed
was used. The [reproduction guide](docs/reproducibility.md) explains the
assumption and a rounding case that can change the count.

## Four other ways to fool a backtest

[Audit Lab](docs/audit-lab.md) makes each error on purpose.
Every value in this table is an annualized Sharpe on synthetic inputs.

| Experiment | First result | With the check |
| --- | ---: | ---: |
| Use a revision before it was available | +20.53 | −0.17 |
| Fill an order on the signal tick | +21.89 | +0.17 |
| Ignore trading and borrowing costs | +0.57 | −0.68 |
| Pick the best of 128 noise strategies | +1.38 | −1.28 out of sample |

Run `python -m microalpha audit-demo --out scratch/audit`. Its [receipt](docs/assets/audit_lab/receipt.json)
describes the files produced. A hash check on that directory gives
`receipt_hashes_only`. Only the market-case format supports the financial
replay above.

## What to use with care

- The public study uses a factor return and modeled costs. It gives no
  evidence about live fills, market impact at a venue or capacity.
- Keep the historical [single run](artifacts/sample_flagship) and
  [walk-forward report](artifacts/sample_wfv) out of performance
  comparisons. Earlier accounts can include cash resets, future
  membership and training windows without enough history. The
  [current example](docs/rolling-accounts.md) tests the repairs on
  invented prices. It leaves positions open at the end of each test.
- In a [separate research campaign](docs/portfolio_evidence_2026-07-11.md)
  six hypotheses missed the promotion criteria. Its confirmation period
  remained sealed. No new holdout was opened here.

See the [API](docs/api.md), [architecture](docs/architecture.md),
[timing checks](docs/leakage-safety.md),
[benchmarks](docs/benchmarks.md), [limitations](docs/limitations.md) and
[historical release](https://github.com/MateoBodon/microalpha/releases/tag/v0.3.0).

OpenAI Codex implemented the replay and simulator repairs, ran the
independent checks and built the readers and guides. The original market generator and its
receipt are unchanged. The [MIT license](LICENSE) covers the code. Third-party
data has separate terms.
