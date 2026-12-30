# CSV replay could read a future quote

Changing the fourth close erased a simulated purchase on the third
date. The [example](COMMANDS.md) uses four rows in order 1, 3, 4, 2.
The earlier single-stock reader delivered events in date order.
Yet when the strategy requested the last two closes on day 2, it
received the prices for days 4 and 2. Both lookup modes did this.

The first three closes were 101, 102 and 103. A strategy that bought
after a rise saw a move from 90 to 102 when day 4 closed at 90.
With day 4 set to 110 it saw a fall instead. Its order disappeared,
along with a one-share fill at 103 and a commission of 0.25 on day 3.
Both files in chronological order gave the same purchase and closing
loss of 0.25 as the three-day control. Price impact was zero.

With two stocks the reader could skip quotes. Listing the same stock
twice also delivered two events per date from a file with just one
quote per date. The execution calendar listed that date only once.
The strict daily panel already rejected malformed calendars.

These checks on [6b159b7](https://github.com/MateoBodon/microalpha/blob/6b159b7ff4a1a83806ec9672561c03c749eb8b01/src/microalpha/data.py)
used constructed regression inputs. We stopped the investigation
at the first evidence of a future price and recorded it before the repair.

## Repair

The [readers](../../../src/microalpha/data.py) now validate the time
index of each nonempty file before slicing it or emitting an event.
They reject missing, repeated, decreasing or timezone-aware timestamps.
The multi-stock reader also rejects repeated symbol names. The strict
daily panel retains its midnight and shared-calendar checks.

Rejecting the file lets the person who supplied it distinguish a second
trade from a correction. Sorting by date and keeping the last row could
quietly substitute a revision for a price available at decision time.

The [regression checks](../../../tests/test_csv_ordering.py) compare
the first three dates with a longer file under two different prices
for the fourth date. Both versions of the longer file agree with the
short history on the order and the fill.

## Historical results

The [January stock simulation](../../flagship_momentum_wrds.md#interpreting-the-earlier-simulations)
used the earlier multi-stock reader. Its exporter ordered records by
ticker and date. The order alone cannot establish uniqueness. No
licensed records were accessed. The tests cannot tell us whether a
particular historical input contained a duplicate or changed a fill.

The [US market study](../../market-case.md) reads a factor table through
[a different function](../../../src/microalpha/market_case.py), which
rejects duplicate dates and sorts the rows. Its results and the
[earlier stock reports](../../../project_state/CURRENT_RESULTS.md)
are unchanged. The original release times remain unknown.
