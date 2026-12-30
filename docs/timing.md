# The return advantage depended on 2017

From January 4 through the end of 2017, the daily volatility rule held
an average of **$1.36 in stocks for every dollar of capital**. It financed
the extra stock by borrowing. The fixed mix kept 62.5% in stocks.
As the market rose, the daily portfolio gained 26.74% against 12.33%
for the fixed mix.

The comparison below starts one session after the [original study](market-case.md)
so both trading schedules have a signal. All three portfolios pay to
rebalance. The gaps use unrounded returns.

<p id="timing-online"><a href="https://mateobodon.github.io/microalpha/timing/">Compare trading schedules and download the annual returns</a></p>

<div id="timing-view" hidden></div>

## Starting in 2018

Leave out 2017 and the return advantage disappears. Leave out any
other single year and it survives. That calculation keeps the trades
made on the remaining dates, including positions carried over from the
year you removed.

A second check starts both accounts in cash before the first return
of 2018. To earn the return dated January 2, each buys stock at the
preceding close and pays for that trade. The daily rule still uses
the previous 21 sessions to set its weight.

Through September 2025 the daily rule earned **9.82% a year**, behind
the fixed mix at **10.37%**. It still had the smaller drawdown, 15.31%
against 22.38%. Capping stock exposure at 100% improved the daily
rule’s return to 9.97% a year, still short of the fixed mix.

The 2018 check followed the review of annual returns. It uses the same
history, so it cannot tell us how the rule would do on new data.

## Waiting one more session

Suppose the rule sets a new weight at Monday’s close. The backtest
applies it to the return from that close to Tuesday’s close.
If the signal arrives too late to trade on Monday, the first full
return it can cover may run from Tuesday’s close to Wednesday’s.
The delayed schedule makes that shift every day.

Across the same **2,197 sessions**, waiting reduced the annual return
advantage over the fixed mix from **1.04 percentage points to 0.53**.
Acting sooner helped by 2.65 points in 2020 and hurt by 1.89 in 2021.

Both comparisons are uncertain. Resampling the three portfolios together
in blocks averaging 15 sessions gave a 95% interval of **−3.28 to +5.30
points** for the daily rule’s 1.04-point lead over the fixed mix.
The two trading schedules hold much more similar positions. The interval
for their 0.51-point difference was narrower, **−0.27 to +1.28 points**,
and also included zero.

## Returns for each part of the backtest

The first period begins on January 4, 2017. Returns compound within
each period. Both schedules use the same 21-session rule.

<table class="period-returns" id="period-returns">
<thead><tr><th scope="col">Year</th><th scope="col">Next session</th><th scope="col">Delayed</th><th scope="col">Fixed mix</th></tr></thead>
<tbody>
<tr data-sessions="250"><th scope="row">2017</th><td data-return="0.267371731402">26.74%</td><td data-return="0.266550425946">26.66%</td><td data-return="0.123297791443">12.33%</td></tr>
<tr data-sessions="251"><th scope="row">2018</th><td data-return="-0.010398055591">−1.04%</td><td data-return="-0.025937865649">−2.59%</td><td data-return="-0.015194585761">−1.52%</td></tr>
<tr data-sessions="252"><th scope="row">2019</th><td data-return="0.170897463165">17.09%</td><td data-return="0.166900107287">16.69%</td><td data-return="0.197568715860">19.76%</td></tr>
<tr data-sessions="253"><th scope="row">2020</th><td data-return="0.137793243626">13.78%</td><td data-return="0.111333136267">11.13%</td><td data-return="0.164110150295">16.41%</td></tr>
<tr data-sessions="252"><th scope="row">2021</th><td data-return="0.127087518159">12.71%</td><td data-return="0.145991277626">14.60%</td><td data-return="0.145672207752">14.57%</td></tr>
<tr data-sessions="251"><th scope="row">2022</th><td data-return="-0.100117550625">−10.01%</td><td data-return="-0.102225438602">−10.22%</td><td data-return="-0.119175463736">−11.92%</td></tr>
<tr data-sessions="250"><th scope="row">2023</th><td data-return="0.187071606815">18.71%</td><td data-return="0.187201326913">18.72%</td><td data-return="0.184778472017">18.48%</td></tr>
<tr data-sessions="252"><th scope="row">2024</th><td data-return="0.178460592173">17.85%</td><td data-return="0.186216528375">18.62%</td><td data-return="0.173339890292">17.33%</td></tr>
<tr data-sessions="186"><th scope="row">2025¹</th><td data-return="0.102227232529">10.22%</td><td data-return="0.083274074056">8.33%</td><td data-return="0.112865829964">11.29%</td></tr>
</tbody>
</table>

¹ Through September 30, 2025. The fixed mix rebalances daily.

The calculation assumes the portfolio can borrow at the rate it earns
on cash. Capping stock exposure at 100% cut the daily rule’s gain in
the first period from 26.74% to 20.30%. The market gained 20.33%.

[Reproduce the comparison](reproducibility.md#trading-costs-and-timing)
or [inspect the trading costs](market-case.md#trading-after-a-price-move).

Codex calculated these sensitivities from the July 2026 Microalpha report
and built the interactive comparison. The [source notes](limitations.md)
describe the limits of the reported data and execution assumptions.
