# What the evidence covers

The study recorded a smaller worst loss and a lower annual return
than holding the market. Against a fixed allocation it recorded a
smaller worst loss and a higher annual return. The uncertainty in
the Sharpe comparison leaves both signs plausible.

## Would the trades have been possible?

The simulation treats each factor return as available after its
dated close. A decision takes effect one observation later. That
protects the calculation against using the same day's return to set
its own weight. Historical dates alone cannot establish when an
investor could have obtained that vintage or executed a trade.

The target can borrow at the daily risk-free rate. Its costs depend
on assumed volume, portfolio size and changes in weights. Both
benchmarks trade for free. Actual financing, spreads, impact and
trading between closes could change the comparison. No trades on
a venue, order capacity or stock-level membership histories were
measured here.

## What does the verifier establish?

| Available material | Check | Remaining question |
| --- | --- | --- |
| Files and receipt | The named files match the recorded hashes. | Who issued the receipt? |
| Complete market report | Recorded weights, costs, summaries and dates reconcile within printed precision. | What history determined the opening position? |
| Matching original input | Calibration, earlier windows and all four candidate scores can be checked. | Was that source vintage available on each date? |
| Input and proposed seed | The ordered selection draws and historical interval endpoints can be compared. | Which seed did the original run use? |

A passing check does not authenticate the publisher or review the
language and figures in a report. Read the omitted checks in the
[replay output](api.md#interpreting-a-pass).

## Is this new evidence about a strategy?

The analysis reuses the same January 2017 to September 2025 history.
The four-lookback comparison asks about mean return. The paired
intervals describe Sharpe over cash with the rule held fixed. A new
definition of Sharpe can change the interpretation of old results
without adding any observations.

The separate stock-selection study reports evaluating candidates
on 2017–22 data and leaving 2023–25 sealed. That boundary belongs
to the stock study alone. The market comparison uses dates through
September 2025 and makes no claim to a fresh holdout.

Codex implemented the replay, checked the estimates against the
original definitions and prepared these guides. The checks establish
agreement between implementations on the recorded history.
