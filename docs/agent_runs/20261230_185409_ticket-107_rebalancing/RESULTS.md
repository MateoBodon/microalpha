# A smaller drawdown, with returns sensitive to the first year

The daily volatility rule had the smaller drawdown whether the accounts
started in January 2017 or January 2018. The return comparison reversed.
[Explore the years](../../timing.md) or [reproduce the calculations](COMMANDS.md).

## A fixed mix also trades

Both accounts start with cash, buy stock at the opening of the study
and pay the same rates on each subsequent trade. The target applies to
capital left after trading costs. All comparisons below use annual
compound returns and drawdowns measured from each portfolio’s own peak.

| January 3, 2017 through September 30, 2025 | Annual return | Drawdown | Annual trading costs |
| --- | ---: | ---: | ---: |
| Daily rule, July report | 11.77% | −15.31% | 6.22 bp |
| Daily rule, after price movements | 11.77% | −15.31% | 6.41 bp |
| Fixed mix, July report | 10.67% | −22.38% | 0 bp |
| Fixed mix, after price movements | 10.66% | −22.38% | 0.46 bp |
| Monthly return to the fixed weight | 10.55% | −22.17% | 0.16 bp |
| US market, including entry | 15.14% | −34.22% | 0.11 bp |

The two worst drawdowns still differ by 7.07 percentage points.
The daily portfolio traded 7.35 times its value a year. The daily
fixed mix traded 0.54 times. Costs here sum the fractions paid per
252 sessions and exclude interest. A basis point is 0.01%.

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
sequence, shifted once more.

| January 4, 2017 through September 30, 2025 | Annual return | Drawdown |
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
