# Did the account earn 7.23% overnight?

On Thursday, 12 November 2020, the account held $932,556.45. On Friday
the log showed $1 million. The positions had disappeared. Nobody sold them.

Friday was the first day of a **new simulation**. Divide the second
balance by the first and you get a 7.23% gain. Check Friday's trades
and you find none. The return that day was zero.

[Step through the six account changes](assets/folds.html) ·
[Reproduce the example](#run-it-locally) ·
[Follow one account instead](#when-the-trades-stop)

[![An index with cash resets ends up 2.31%. Linking the same returns gives a 10.08% loss.](assets/fold-link.svg)](assets/folds.html)

## Where the return comes from

This exercise uses six invented securities. Every test starts with $1 million
in cash. For the first return, divide the first marked balance by that
opening cash and subtract one. After that, use yesterday's close **in the
same account**. Start the index at 100. Multiply it by one plus each
day’s return.

| Test | Closing balance | Return | Index |
| --- | ---: | ---: | ---: |
| 10 Jul – 10 Sep 2020 | $1,043,553.35 | +4.36% | 104.36 |
| 11 Sep – 12 Nov | $932,556.45 | −6.74% | 97.32 |
| 13 Nov – 14 Jan 2021 | $987,601.36 | −1.24% | 96.11 |
| 15 Jan – 18 Mar | $988,158.56 | −1.18% | 94.97 |
| 19 Mar – 20 May | $980,045.50 | −2.00% | 93.08 |
| 21 May – 22 Jul | $944,294.03 | −5.57% | 87.89 |
| 23 Jul – 23 Sep | $1,023,097.92 | +2.31% | **89.92** |

Join the dollar balances directly and the first six results cancel out.
You finish up **2.31%**, exactly what the last account made. Compounding
the underlying returns gives **−10.08%**. Both calculations use the same
315 marks and 130 fills.

Each test stops at the last available mark in its window. Some positions
are still open. To trade continuously you would have to carry those
positions or sell them, pay for the trades and decide how to size the next
portfolio. The index answers a narrower question. What happens if each
test earns its own return on fresh capital?

## What changed in the simulator

In the [earlier revision](https://github.com/MateoBodon/microalpha/tree/89a31f7ce2705893d5be9ab5c5fa48c9eb417af5),
the eight test windows shared seven dates. Removing duplicate dates left
the next cash reset in the series. One restart appeared to earn 22.29%.
All 32 candidate scores in training were zero. The strategy could also
consult the last membership list of a month before the month was over.
The [original diagnosis](agent_runs/20261228_004032_ticket-100_replay-guide/RESULTS.md)
is preserved.

The new schedule starts on 2 January 2020. Each training window spans
189 days from first date to last, so it contains 190 calendar dates.
Testing begins the next day and lasts exactly 63 calendar days. The
synthetic panel has every weekday, including some exchange holidays.
That gives 136 training observations and 45 test observations per window.
The data stop on 24 November 2021. An eighth complete test would require
25 November, so seven tests fit.

Four candidates combine two fractions for the long portfolio (35% or
45%) with two momentum skips (one or two months). Earlier prices provide
the missing history. Rank the four candidates on their training Sharpe
ratios and keep the winner for the next test. Training windows overlap
one another. No two test windows share a date.

### What the strategy knows

For a monthly decision, use the latest membership list dated strictly
before the decision and price history through the prior observation.
The current close can size an order. The two slices can fill only on
later sessions. [Trace the clocks](leakage-safety.md) or choose a decision
in the [interactive example](assets/folds.html).

The last membership list is dated 31 December 2020. Nine of the 14 test
decisions use it, including the decision on 1 September 2021. That is
244 days later. A list can be old and still pass a timing check.

### What an order can spend

An order starts with the gap between a target and the **filled** holding.
Suppose two buy orders each ask for $80 and the portfolio has $100 of
remaining capacity. Each order fits on its own. Together they need $160.
The planner reserves room for the batch at decision prices. A pending
sale cannot free up room under a limit. With a portfolio sector cap,
an existing holding occupies its slot until the exit fills. The rolling
example limits the number of names in each sector separately for the
long and short selections.

This check applies before fees or price changes. It cannot guarantee
future leverage or an exit price. The
[order examples](https://github.com/MateoBodon/microalpha/blob/094d591108efa1d8b29e6300f601c09ab40aeaf6/tests/test_rebalance_admission.py)
include partial fills, reversals and outstanding exits.

## How much did the fill assumption matter?

For each slice, the immediate-or-cancel model estimates how many shares
fill. It uses the slice size, fixed estimates of average daily volume
and spread, volatility through the fill-date close and a queue simulation
with seed 2025. The fill-date close sets a ceiling for buys and a floor for
sales. All 130 fills landed at that close. Zero measured slippage follows
from the price rule.

| Experiment | What stays fixed | Closing index |
| --- | --- | ---: |
| Immediate or cancel | Original synthetic run | **89.92** |
| Reprice the fills | Same dates, quantities and borrowing | **89.40** |
| Rerun with market orders | Same inputs and parameter grid | **89.22** |

The original run paid $110.58 in commissions and $8,990.37 in borrowing
across seven accounts. Charging the market model on those exact fills
adds $5,782.36. A fresh market-order run also changes later position sizes.
It produces the same seven parameter choices and the same fill count,
with $6,056.35 of modeled slippage, $116.90 in commissions and $9,353.63
in borrowing fees. The dollar totals add the bills of seven accounts.
The index compounds their returns.

Try 13 January 2021 on the second chart. The market-order run reached
95.00 while the original was at 94.97. The market model was ahead on six dates.
The extra charges hurt when trades stay fixed. Changing the orders
also changes which shares the account owns when prices move.

## Run it locally

Start with the [pinned installation](index.md#try-the-checks). From the root
of that checkout, run one command.

```bash
python scripts/build_fold_reader.py
```

Open the `reader` path printed at the end. The page works offline.
Each invocation gets a fresh folder under `artifacts/_local/rolling`.
Keep the folder private. Its run manifests and `summary.json` can contain
local paths. The HTML contains only audited numbers, dates and explanatory
text.

- `ioc` and `market` each contain one run with the ledger, fills,
  configuration, input digest, training scores, `linked_report.md`
  and a plot. The price files stay in the checkout.
- `summary.json` records the two run paths and the reconstruction errors.
  Look for 5,600 checked training draws per execution rule.
- To print all six restarts and compare the two ways to join accounts,
  use the [short example](examples.md#inspect-fold-boundaries).

## How to challenge the result

The [cash replay](https://github.com/MateoBodon/microalpha/blob/094d591108efa1d8b29e6300f601c09ab40aeaf6/scripts/audit_sample_folds.py)
uses the Python standard library. It starts each account from cash, charges
the daily borrow rate on carried shorts, books each signed fill and checks
balances, inventory, exposure and returns. It also rebuilds the ranking
from the stored training panel and counts exceedances in the saved draws.

The [reader builder](https://github.com/MateoBodon/microalpha/blob/094d591108efa1d8b29e6300f601c09ab40aeaf6/scripts/build_fold_reader.py)
reconstructs the draws separately. Each training window uses 800 stationary
bootstrap draws with expected block length 20. All four centered candidates
share the sampled dates on a draw. The random generator restarts with the
same seed, 321, in each window. Count the visits to each date and use
those frequencies to compute the four studentized means. Compare the
largest value, floored at zero, with the saved value in that exact position.
A swap within a window can preserve the p-value while failing this test.

These tests concern each **training** window. Pooling the maxima would
give no valid significance test for the linked returns.

The [second strategy implementation](https://github.com/MateoBodon/microalpha/blob/094d591108efa1d8b29e6300f601c09ab40aeaf6/tests/fold_reference.py)
uses a different solver for the risk allocation. Across the two runs it
checks 7,616 training returns, 630 test returns and 260 fills. It shares
the input panel and the stated assumptions. A matching result cannot
validate the assumptions against an exchange.

A separate [calendar test](https://github.com/MateoBodon/microalpha/blob/094d591108efa1d8b29e6300f601c09ab40aeaf6/tests/test_sample_fold_audit.py)
uses five complete tests through 20 May 2021, then a final interval from
1 July to 24 November. The first 225 observations match the seven-window
run. Another replay checks 105 observations and 44 fills in the final
interval. Those dates overlap the other experiment. They test the split
in the code and offer no fresh evidence of trading performance.

## When the trades stop

The [single-account example](examples.md#run-the-sample-portfolio) uses
different settings. It follows one book through 495 observations. Its
$1 million turnover limit applies to the entire run. The last fill came
on 2 July 2020, by which time buys and sales had used $999,971.04.
The book went another 364 observations without a trade. The full 20%
drawdown occurred during that stretch.

[![The account spent 364 observations holding positions after its last trade, including the full 20% drawdown.](assets/last-fill.svg)](assets/last-fill.svg)

Commissions cost $12.18. Borrowing shares cost $16,086.46. Here is the
closing profit or loss if only the borrowing bill changes.

| Borrow rate | Bill | Gain or loss |
| --- | ---: | ---: |
| Zero | $0.00 | +$4,710.38 |
| Half | $8,043.23 | −$3,332.85 |
| Recorded | $16,086.46 | −$11,376.08 |
| Double | $32,172.91 | −$27,462.54 |

The figures are rounded after scaling the charges.
This comparison fixes every fill. A new simulation at different rates
could change the orders. The $28.96 left under the turnover limit
cannot, on its own, explain why every later target produced no order.

### How would a simpler choice have done?

Over the same 495 closes, cash paid no interest and kept the full
million. The account lost 1.14% after costs. Buying every name on
the first available list lost more, even before costs. The last column
shows the largest decline from a previous high.

| Choice | Balance | Return | Worst fall |
| --- | ---: | ---: | ---: |
| Cash | $1,000,000.00 | 0.00% | 0.00% |
| Account, net | $988,623.92 | −1.14% | 20.00% |
| Index, gross | $960,075.84 | −3.99% | 23.38% |

The first list is dated Friday 31 January 2020. Monday is the first
decision close with an older list. At Tuesday’s close, 4 February, the
price index divides the money equally among those six names. It holds
the resulting shares to the end. It earns zero before entry.

This comparison gives the loss some context. The index is long only,
uses fractional shares and pays no fees. The account can hold shorts,
pay for borrowing and leave part of its capital idle. Those differences
alone could change the result.

OpenAI Codex implemented the repairs, built the reader and performed
these checks on synthetic data. The [market study](market-case.md) has
its own ledger and a different research question.
