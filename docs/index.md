# Microalpha

A backtest can reproduce its own mistakes. Microalpha records the decisions,
orders and costs in a daily ledger so a second implementation can check them.

## How much risk did the strategy avoid?

Over 2,198 sessions ending September 2025, the volatility target reduced
maximum drawdown from 34.2% to 15.3% while returning 11.8% annualized,
below the market's 15.1%. The historical report measured return relative
to zero. Measured relative to cash, the strategy's Sharpe was 0.83 and
both benchmarks scored 0.71. The paired 95% interval for the difference
spans zero. The four-lookback test of differential return gave `p=0.4665`.

![A gap of 0.122 with uncertainty on either side of zero at every block length](assets/replay_intervals.svg)

## Check the result

The synthetic replay challenges the verifier with incorrect exposures,
costs and benchmark returns whose hashes match their receipts. It catches
all 16 injected errors. The clean ledger passes.

```bash
git clone https://github.com/MateoBodon/microalpha.git
cd microalpha
git switch feat/ticket-100-market-audit
python -m pip install .
python -m microalpha replay-test
python -m microalpha verify docs/assets/market_case
```

Use this checkout for the new commands. Install from this repository because the namesake package on PyPI is an unrelated third-party project.

[Inspect the real-data method, daily ledger, folds, source manifest, and
receipt →](market-case.md)

## Can an audit spot a known error?

![Audit Lab paired results](assets/audit_lab/audit_lab.svg)

Audit Lab injects data leakage, same-tick execution, omitted costs, and naive
model selection into a deterministic known-ground-truth fixture. The safe path
blocks or removes each failure, while a labeled positive control still passes.

```bash
python -m microalpha audit-demo
python -m microalpha verify docs/assets/audit_lab
```

All Audit Lab values are synthetic software-test outputs, never market or alpha
claims.

## Guide to the evidence

1. [Market Risk Case](market-case.md) — real data, baselines, costs, folds,
   uncertainty, lineage, and honest inference.
2. [Audit Lab](audit-lab.md) — known-ground-truth correctness fixtures.
3. [Architecture](architecture.md) — event scheduling and component boundaries.
4. [API](api.md) — portable CLI and Python extension points.
5. [Reproducibility](reproducibility.md) — schemas, receipts, and clean-run gates.
6. [Limitations](limitations.md) — what the system does not prove.

The [licensed-data research case](portfolio_evidence_2026-07-11.md) documents a
separate negative discovery campaign: six mechanisms failed frozen promotion
gates while the 2023–2025 confirmation set remained sealed.
