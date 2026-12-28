# Microalpha

On Thursday a model asks for 77% market exposure. On Friday the ledger
says 141%. A checksum can tell you that the file survived a download.
To find the trading error, you need Thursday’s decision.

[Try all 16 edits](assets/replay.html) ·
[Follow seven accounts](assets/folds.html) ·
[Read the ledger](market-case.md) ·
[Explore the drawdowns](https://mateobodon.com/work/microalpha)

## Try the checks

Start with a new Python environment. This example uses a POSIX shell
and Python 3.12. The source supports 3.10–3.13. The namesake package on PyPI is an unrelated third-party project.

```bash
git clone https://github.com/MateoBodon/microalpha.git --filter=blob:none --no-checkout
cd microalpha
git sparse-checkout set src scripts tests docs/assets/market_case docs/assets/audit_lab configs data/sample
git checkout --detach 094d591108efa1d8b29e6300f601c09ab40aeaf6
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install .
python -m microalpha replay-test
python -m microalpha verify docs/assets/market_case --require-market
```

This checkout includes the focused tests. If you have access to the
historical factor input and want to reproduce the full market analysis,
include `data/factors` in the original sparse selection. Changing the
selection later can remove ignored run directories.

The first command after installation makes a synthetic report, changes
one entry at a time and updates its checksum. The original validator
accepts all 16 edits. The replay catches every one. The second command
reads an existing market report. See the [reproduction guide](reproducibility.md)
to go from published rows to the original resampling experiment.

## Seven accounts, six restarts

The last synthetic account earned 2.31%. If you join the balances
directly, that becomes the return for all seven accounts. What happened
to the first six? At each restart the simulator supplied fresh cash.

[![Seven independent accounts. The last one made 2.31%, while their linked returns lost 10.08%.](assets/fold-link.svg)](assets/folds.html)

[Check the arithmetic](rolling-accounts.md) or run
`python scripts/build_fold_reader.py`. Open the printed `reader` path to
try the same trades under a different cost assumption.

## What did taking less risk cost?

Over 2,198 sessions ending in September 2025, the volatility target reduced
the worst drawdown from 34.2% to 15.3%. It earned 11.8% annualized, below
the market’s 15.1%. Against cash, its Sharpe was 0.83. Both benchmarks
scored 0.71. The difference is small relative to its uncertainty.

[![Paired differences in excess Sharpe. All three intervals cross zero.](assets/replay_intervals.svg)](assets/replay_intervals.svg)

The [market study](market-case.md) uses a fixed rule and a separate
annual summary. A [second test](market-case.md#how-many-draws-beat-the-strategy)
replays the comparison across four lookbacks. Neither establishes alpha.

## Choose an experiment

| If you want to… | Start with… |
| --- | --- |
| Find a mistake in a ledger | [Recorded trials](assets/replay.html) and [CLI examples](examples.md) |
| Find a cash reset in the returns | [Rolling accounts](rolling-accounts.md) and [interactive comparison](assets/folds.html) |
| See a model profit from data it could not have had | [Audit Lab](audit-lab.md) |
| Trace an order through the simulator | [Architecture](architecture.md) and [timing checks](leakage-safety.md) |
| Call the verifier from a program | [Python API](api.md) |
| Understand what a pass means | [Reproducibility](reproducibility.md) and [limitations](limitations.md) |

**Keep the older rolling examples out of performance comparisons.**
The [boundary diagnostic](examples.md#inspect-fold-boundaries) shows a
cash restart that looked like a daily gain. The [research record](portfolio_evidence_2026-07-11.md)
also preserves an earlier campaign in which six hypotheses failed their
promotion tests and the confirmation period remained sealed.

OpenAI Codex implemented and tested the replay and simulator repairs,
created the interactive examples and prepared this guide.
