# What the market replay establishes

A lower drawdown can make a strategy useful even when there is little evidence
that it improves returns. In 2,198 sessions, targeting volatility reduced
the worst loss from a previous high from 34.22% to 15.31%. The cost was a
lower annualized return, 11.77% against 15.14% for the market. Both figures
describe one retrospective comparison.

## Three checks worth repeating

| Question | Check | Result |
| --- | --- | --- |
| Can a report be internally inconsistent even when every hash matches? | Change one field, recompute its hash and replay the trading rule. | The original validator accepted 16 corrupt ledgers. The replay rejected each and accepted the clean one. |
| Does matching market risk change the comparison? | Scale the market’s excess returns by a fixed positive fraction and hold the balance in cash. | Its excess Sharpe stays at 0.706. The dynamic strategy earned 0.828. |
| Is the difference distinguishable from zero? | Resample the same dates jointly in blocks with a mean length of 15 sessions. | The paired 95% interval spans −0.240 to +0.478. Two other block lengths also include zero. |

The [method and commands](market-case.md) separate the cash-adjusted
comparison from a different selection test. For that test, 932 of the
1,999 recorded maxima meet or exceed the observed statistic. Including
the observed result gives 933/2,000 or 0.4665. Neither test establishes alpha.

Try [changing an exposure](assets/replay.html) to see why a checksum
alone misses a trading mistake. For a deeper check, [regenerate the
draws](reproducibility.md). With the original factor input and an
explicit seed assumption, the replay matches all 1,999 maxima in order
and all four endpoints of two historical intervals.

## A separate software test

[Audit Lab](audit-lab.md) shows how a backtest can exploit revised data,
fill an order too early, omit costs or select a lucky strategy. The extreme
ratios there come from constructed examples. They measure how a bug can
distort a calculation.

The [v0.3 release](https://github.com/MateoBodon/microalpha/releases/tag/v0.3.0)
preserves the original work. OpenAI Codex wrote the replay, independent
challenges and accompanying analysis. This review makes no claim about
the ability to execute the historical strategy in a live market.
