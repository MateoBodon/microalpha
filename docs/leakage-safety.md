# Decision timing<span id="decision-dates-and-data-availability"></span><span id="which-date-governed-the-decision"></span>

The [market study](market-case.md#what-the-dates-mean) uses returns
through the close on **30 December 2016** to set the stock allocation
for **3 January 2017**, the next trading day. If the rule used the 3 January return
to set that weight, it would already know the outcome.

The model assumes an investor could see the 30 December factor return
after the close. To check that assumption we would need the original
release time and value. Even a later correction dated 30 December
could change the January position in a replay.

## Prices in file order

A simulator can deliver events in the right order and still give a
strategy tomorrow’s price. In earlier versions, the single-stock CSV
reader sorted the events it sent to the strategy. When the strategy
asked for the last two prices, the reader searched the file in its
original order. A later quote could slip into that history and change
an earlier order. The multi-stock reader could skip a quote when it
merged unsorted files.

The [CSV readers](https://github.com/MateoBodon/microalpha/blob/main/src/microalpha/data.py)
now check the whole file before selecting dates. For each symbol,
supply a `close` column and put the timestamp in the first column.
List each symbol once. Within a file every row needs a timestamp
later than the one above it. Two stocks can share the same timestamp.

Write the timestamps without time zone offsets. For intraday quotes,
convert every file to a common clock before removing the offsets.
Otherwise two trades an hour apart could appear simultaneous.

If the reader rejects a file, check the original timestamps and the
meaning of any repeated row. Two prices stamped with the same date
might be separate trades or a correction. Keeping the last row could
introduce a revision that was unavailable at the decision time.

The [regression test](https://github.com/MateoBodon/microalpha/blob/main/tests/test_csv_ordering.py)
changes a later quote and checks the earlier order and fill. It also
checks the price history and the next available execution time.
The market study uses a [separate factor reader](https://github.com/MateoBodon/microalpha/blob/main/src/microalpha/market_case.py)
that sorts dates and rejects duplicates.

## Missing quotes

Suppose a trader asks to buy 80 shares in four equal parts, one per
quote. Two quotes arrive before the stock stops trading. The first
purchase should still be 20 shares. The earlier simulator divided
80 by the number of quotes it found in the rest of the file. It
bought 40 shares at the first quote and another 40 at the second.
A later halt could change a purchase that had already happened.

The [order engine](https://github.com/MateoBodon/microalpha/blob/main/src/microalpha/engine.py)
now fixes the quantities when the order arrives. Each new quote for
that stock gives the next part of the order one chance to trade.
A price carried forward from an earlier session can value the
position while the stock is halted. It cannot trigger a purchase.

If both purchases fill, the account holds 40 shares and the other
40 expire at the end of the test. If each purchase fills halfway,
the account holds 20 shares. Another 20 went unfilled at the two
quotes and 40 never reached a quote. The [order record](architecture.md#unfilled-shares)
distinguishes these cases.

The [missing quote test](https://github.com/MateoBodon/microalpha/blob/main/tests/test_quote_slices.py)
keeps a second stock trading over the entire period. Shortening the
first stock’s history must leave its earlier trades, fees, cash and
holdings unchanged.

## Stock selection and fills

For a [simulated order](architecture.md#trace-one-decision), compare
the membership snapshot and last ranking price with the time of the
decision. A list published later can reveal which companies survived.
A list available earlier can still be stale.

The engine waits for the next quote even across a long gap.
A real order might expire during a halt. Check the time in force
and the treatment of delistings before interpreting the fills.
If a report joins separate tests, [check the account boundaries](rolling-accounts.md).
Removing a duplicate date alone cannot fix a cash reset.
