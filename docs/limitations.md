# Evidence and limitations<span id="what-the-evidence-covers"></span>

The daily rule had a smaller worst drawdown than both benchmarks.
It earned more than a fixed mix of stocks and cash and less than the
US market. Whether an investor could have earned those returns depends on
when the data arrived and how the trades could have been executed.

<a id="would-the-trades-have-been-possible"></a>

## Information and execution

The model treats a factor return as known after its dated close.
It applies the new weight to the following session. That order of
operations keeps a return from setting its own weight. It cannot
tell us when an investor first saw this version of the data or
whether an order placed then could earn the full next return.

In the July report, the benchmarks trade for free and the rule
borrows at the cash rate. A [second calculation](market-case.md#trading-after-a-price-move)
charges every portfolio for rebalancing and tests higher borrowing
rates. [Applying each target one session later](timing.md#waiting-one-more-session)
tests sensitivity to timing. None of these calculations measures
actual fills, financing terms or market capacity.

<a id="is-this-new-evidence-about-a-strategy"></a>

## Reuse of the same history

The cash comparison uses the same January 2017 to September 2025
history as the original study. Subtracting cash changes the meaning
of the ratio without adding any observations. The later cost and
timing checks reuse those returns. The January 2018 start was chosen
after inspecting the results for each year.

The [paired intervals](market-case.md#how-uncertain-is-the-difference)
measure Sharpe uncertainty for a fixed rule. The
[four-rule test](reproducibility.md#two-different-questions) compares
average daily return. Both rely on the historical dependence between
observations being a useful guide to uncertainty.

The [separate stock study](flagship_momentum_wrds.md) evaluated
candidates on 2017–22 data and reports leaving 2023–25 sealed.
That boundary belongs to the stock study alone. The market comparison
uses dates through September 2025.

<a id="what-does-the-verifier-establish"></a>

## Scope of verification

- **Receipt.** The listed files match the recorded hashes. Someone
  can change a file and replace its hash. The receipt alone cannot
  authenticate the publisher.
- **Complete report.** The verifier checks dates, costs, weights
  and summaries within the precision of the stored numbers. Earlier
  observations are still needed to reconstruct the opening position.
- **Matching input.** The replay can check the calibration and every
  candidate score. A fingerprint cannot establish when the series
  became available or who may redistribute it.
- **Input and proposed seed.** Matching the ordered draws and interval
  endpoints shows that the chosen seed reproduces the results.
  The original receipt left the seed out.

The verifier does not inspect the report's prose or graphics.
[Read the scope fields](api.md#interpreting-a-pass) with the result.

## Sources and contributions

The July 2026 report identifies the Kenneth R. French Data Library as
the source of the daily US market and risk-free returns via an earlier
WRDS workflow. Its source labels are fixed in the generator.
[Data permissions](wrds.md) remain separate from the code license.

Codex implemented and tested the market replay and the simulator
repairs, checked the estimates against the original definitions and
calculated the cost and timing comparisons. Codex also built the
interactive guide.
