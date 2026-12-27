# What survived the replay

When given the published input, the replay checked the dates, exposures
and turnover for 2,198 sessions, rebuilt the four observed statistics, and
reconciled five historical paths and nine annual folds. There were no
skipped numerical checks on this input.

The dynamic strategy had less drawdown and a lower annualized return than
the market. Its excess Sharpe was 0.8275 against 0.7058. The paired interval
for the difference includes zero at all three block lengths. Of the 1,999
stored maxima, 932 meet the threshold. The corrected differential-return
test gives 0.4665. This sample does not establish alpha.

A separately staged challenge exposed two earlier verifier mistakes.
A statistic floored at zero must count every tied draw. In addition,
recomputed hashes alone had left false summary numbers undetected. The
current regression tests cover both mistakes.

The input matches the existing repository snapshot. It cannot establish
publisher authenticity, the historical availability of each vintage, or
tradability. The replay counts recorded maxima. Generating a fresh set
would answer a different reproducibility question.
