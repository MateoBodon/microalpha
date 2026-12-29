# Decision dates and data availability<span id="which-date-governed-the-decision"></span>

The first return in the [market study](market-case.md#what-the-dates-mean)
is dated **3 January 2017**. Its stock weight comes from the close on
**30 December 2016**, the preceding session. Looking up the previous
calendar day would miss that decision. Using the 3 January return to
set its own weight would let the rule see the result in advance.

The model assumes the 30 December factor return was available after
that close. A later correction to a December value could also change
the January position in a reconstruction. Testing what an investor
knew requires the original release times and values.

## Stock selection and fills

For a [simulated order](architecture.md#trace-one-decision), compare
the membership snapshot and last ranking price with the time of the
decision. A list published later can reveal which companies survived.
A list available earlier can still be stale.

A scheduled fill requires a matching symbol and event time. Check
cancellations and missing events after halts and delistings.
If a report joins separate tests, [check the account boundaries](rolling-accounts.md).
Removing a duplicate date alone cannot fix a cash reset.
