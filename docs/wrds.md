# Licensed data and historical membership<span id="local-data-and-membership-dates"></span>

Access to a dataset and permission to redistribute it are separate
questions. Keep exports, credentials and any files that reveal source
observations outside the repository and documentation build. Check
the provider's terms for both the intended use and the proposed output.

## Reconstruct the universe on each decision date

Selecting stocks using membership at the **end** of a test window
can drop a company that disappeared during the test. It can also add
a company before the date it actually joined.

Use stable identifiers and the membership intervals known on each
decision date. Preserve the release time and original version of sector
classifications, corporate actions and subsequent corrections. Account
for delistings, cash distributions and missing observations. An absent
quote gives no evidence that the last price was still executable.

Check the first and last observations in the [completed stock study](flagship_momentum_wrds.md)
before interpreting a configured date range. Keep training, validation
and confirmation dates separate. The [US market study](market-case.md#what-the-dates-mean)
uses a different series and calendar.
