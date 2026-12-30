# A smaller drawdown, with returns sensitive to the first year

The daily volatility rule had the smaller drawdown whether the accounts
started in January 2017 or January 2018. The return comparison reversed.
[Explore the years](../../timing.md) or [reproduce the calculations](COMMANDS.md).

## A fixed mix also trades

From January 3, 2017 through September 30, 2025, the daily rule had
a smaller worst drawdown by 7.07 percentage points. That gap barely
changed when the fixed mix also paid to trade.

In the July report the daily rule paid only when the target changed.
In the new calculation both portfolios start in cash, pay to enter the
market and pay the same rates to restore their weights after prices
move. The target applies to capital left after trading costs.

| Portfolio | Annual return | Worst drawdown |
| --- | ---: | ---: |
| Daily rule, July report | 11.77% | −15.31% |
| Daily rule, revised | 11.77% | −15.31% |
| Fixed mix, July report | 10.67% | −22.38% |
| Fixed mix, revised | 10.66% | −22.38% |
| Fixed mix, monthly | 10.55% | −22.17% |
| US market, with entry | 15.14% | −34.22% |

The daily rule traded 7.35 times its value a year and the fixed mix
traded 0.54 times. Annual trading costs sum the fractions paid per 252
sessions, excluding interest. A basis point is 0.01%.

| Annual trading costs | July report | Revised |
| --- | ---: | ---: |
| Daily rule | 6.22 bp | 6.41 bp |
| Fixed mix | 0 bp | 0.46 bp |
| US market | 0 bp | 0.11 bp |

Restoring the fixed weight monthly reduced its annual trading costs
to 0.16 basis points.

At five times the assumed charges, annual returns were 11.48% and
10.64% for the daily and fixed rules. Separately, charging one and
three percentage points above cash on borrowing reduced the daily
rule’s annual return to 11.67% and 11.48%. With a 100% stock limit
it earned 11.22% and lost 14.39% in its worst decline.

Changing the size used in market impact to the portfolio’s current
value, or starting both portfolios already invested, moved the annual
return difference by less than 0.01 percentage points in either case.

## When trades take effect

The timing study starts one day later so that both schedules have
a recorded signal. A new weight applies to the next close-to-close
return or the one after it. The second schedule uses the same target
sequence, shifted once more. Both comparisons run from January 4, 2017
through September 30, 2025.

| Portfolio | Annual return | Worst drawdown |
| --- | ---: | ---: |
| Daily rule | 11.65% | −15.31% |
| Delayed rule | 11.14% | −16.47% |
| Fixed mix | 10.60% | −22.38% |
| US market | 15.04% | −34.22% |

The following differences use unrounded returns. The 95% intervals
come from 1,024 paired stationary resamples with runs averaging 15
sessions. They preserve the alignment of the portfolios and do not
repeat the choice of trading rule.

| Annual return difference | Percentage points | 95% interval |
| --- | ---: | ---: |
| Daily minus fixed | +1.04 | −3.28 to +5.30 |
| Delayed minus fixed | +0.53 | −3.96 to +4.96 |
| Daily minus delayed | +0.51 | −0.27 to +1.28 |

## Dependence on 2017

The annual breakdown and fresh start below followed the initial
comparison. Only the omission of 2017 put the fixed mix ahead of both
trading schedules. Omissions keep the positions on the remaining dates.

The first 250 common sessions included 246 with stock exposure above
100%. The average weight was 135.92%. The daily rule gained 26.74% in
that period. Capping the weight at 100% reduced its gain to 20.30%.
The fixed mix gained 12.33%.

Each fresh account buys stock at the close preceding the first return
of 2018. The daily rule uses the preceding volatility history. Over the
remaining 1,947 sessions the annual returns were 10.37% for the fixed
mix, 9.82% for the daily rule, 9.97% with its weight capped at 100% and
9.26% with the original weights delayed one more session. Drawdowns
remained smaller for both schedules. This comparison uses the same
history that motivated it.

Codex implemented the follow-up and calculated these results from the
published report. See the [source limitations](../../limitations.md).
