# Historical momentum comparison

The January 2026 stock study ranked momentum rules against one another.
The field labeled `SPA` in that report compared the best candidate
with the other candidates. Its **0.015** p-value cannot establish
that a strategy beat cash or another investable benchmark.

The run, `2026-01-26T01-22-23Z-e76eb4d`, used
`configs/wfv_flagship_wrds.yaml`. Its four windows covered
2 January 2013 through 2 November 2017. The scheduled span and
[observed returns](flagship_momentum_wrds.md) differ. In particular,
a configuration value of 252 does not guarantee 252 trading sessions.

## Reading the recorded figures

The original summary reported a net HAC Sharpe ratio of 0.27,
a maximum drawdown of 3.41% and annual compound return of 0.72%.
It recorded $125 of commissions, zero slippage and no borrow figure.
The cost assumptions in a configuration cannot establish that every
charge reached the account.

The market proxy and cash rows in the baseline table both showed
zero return and zero drawdown. The report measured strategy turnover
in dollars and baseline turnover in portfolio weights. Those entries
cannot support a direct comparison. The original candidate ranking
and the controls for an investable benchmark answer different questions.

## Related records

- [2018–19 evaluation](results_wrds_resume.md) for the same run
- [July 2026 validation](portfolio_evidence_2026-07-11.md) of a separate set of stock signals
- [Membership and release dates](wrds.md) for historical universes

The original tables and diagnostic figures remain in the archived
record for this run. The [accounting tests](audit-lab.md) check
software behavior and cannot validate the historical ranking.
