# Missing quotes and earlier fills

Removing the last two quotes for one stock doubled the first purchase
from 20 shares to 40. The order, the first two prices and the trading
calendar for the other stock were identical. This was a controlled
test of the order engine using constructed prices.

The [earlier code](https://github.com/MateoBodon/microalpha/blob/923672062a1449af9621d112bd3c346259fc940d/src/microalpha/execution.py)
spread each order across however many future quotes it found. The
guide disclosed that it assumed known event times. An exchange
calendar can tell us when the market opens. It cannot tell us which
stock will stop trading. We recorded the timing risk before changing
the model and excluded the old fills from performance claims.

## Four intended purchases

Submit an order for 80 shares after the first close. Use a price of
102 for the next quote, followed by 103, 104 and 105. Commission is
0.25 per share and price impact is zero. In the shorter file the
stock stops reporting after 103. A second stock keeps trading.

Both versions agree when all four quotes arrive. Cutting the file
short used to change the first two purchases.

- **Equal quantities.** Both TWAP and the engine’s VWAP buy 20 shares
  at each of four quotes. With only two quotes, the old engine bought
  **40 and 40**. The new one buys **20 and 20**.
- **Shortfall.** At an urgency ratio of 0.5 the four purchases are
  43, 21, 11 and 5 shares. With two quotes, the old engine bought
  **53 and 27**. The new one buys **43 and 21**.

In the shorter run, the repaired TWAP account holds 40 shares.
From an opening balance of 50,000, it spends 4,100 on stock and 10
on commission, leaving 45,890 in cash. The other 40 shares expire.
The shortfall order leaves 16 shares unfilled.

If no quote follows the order, the queue records all 80 shares under
`end_of_data`. The previous code rejected the order at submission.

The [replay](../../../tests/test_quote_slices.py) also covers partial
fills. Two half-filled attempts on 20 shares each leave 20 shares
unfilled at observed quotes and 40 that never get a quote.

## Decision timing

A second error appeared at a daily rebalance. A two-part order placed
on February 3 had only one opportunity to trade by February 4. The
old engine allowed a new decision on February 4 if the sample ended
that day. Extending the sample to February 7 made the same decision
fail because the second part was still pending. The corrected engine
[blocks the rebalance](../../../tests/test_rebalance_admission.py)
in both runs.

Direct summaries of sliced orders had two separate accounting issues.
They could report a timestamp later than the last successful fill
and give a one-share fill the same weight as a larger fill when
averaging slippage. The summary now uses the last fill time and
weights slippage by shares.

## Scope

The standard quote queue waits for the next observed price of the
stock, even across a long gap. It does not simulate order expiry
during a halt. Custom planners, subclasses and the limit order book
retain their own timing rules. Direct `VWAP.execute` uses volumes
that are known only after the trades.

No licensed inputs were used. The tests cannot identify affected
orders in the earlier stock research. The [market study](../../market-case.md)
reads daily factor returns without sending orders to this engine.
Its reported figures are unchanged.
