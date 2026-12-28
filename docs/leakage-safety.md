# Which date governed the decision?

An observation date identifies a period. A release date identifies
when the strategy could have learned the value. A fill date says
when the portfolio changed. Keep all three when evaluating a rule.

For the [US market study](market-case.md#what-the-dates-mean), the
model assigns information to the close and applies the weight one
observation later. This assumes timely access to the factor. A
subsequent correction to a past return can change an earlier weight
in the reconstructed history.

In the [daily simulator](architecture.md#trace-one-decision), compare
the membership snapshot and last price used to rank securities with
the decision timestamp. Check the age of the snapshot even when its
date precedes the decision. A planned fill must match its symbol and
scheduled event. A schedule based on future event times can fail
during a halt or after a delisting.

Earlier reports can overlap test dates or join balances across
accounts. Removing a duplicate date alone cannot fix a cash reset.
[Rebuild returns within each account](architecture.md#link-returns-across-accounts).
