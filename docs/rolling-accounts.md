# Checking the first return of each test<span id="joining-independently-funded-tests"></span>

At a change of test account, compare the first marked balance with
**that account's opening cash**. A first balance below opening cash
means a loss, even when the new account is larger than the old one.

The simulator records the test identifier, local balance, opening
cash and linked index. Recompute the first return in each test from
the opening cash. Use the preceding balance within the same test for
every later return. The [linking formula](architecture.md#link-returns-across-accounts)
shows how each return changes the index.

## Boundary checks

- The first mark includes fills and fees. Starting the index at that
  mark would hide the opening cost.
- Test dates must not overlap. Count the observations inside each
  window, since calendar lengths include nontrading days.
- Open holdings at the final mark do not pass to the next account.
  The linked series omits the cost of liquidating or carrying them.

The [US market study](market-case.md) uses one continuous history.
Its January returns carry the previous session's exposure across the
year boundary.
