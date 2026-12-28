# Replay and documentation review

## Stop on the rolling simulator

Running the bundled `wfv_flagship_sample.yaml` example exposed a break in the published equity curve. Eight independently funded simulations overlap on seven calendar boundaries. The balance after Friday 13 November 2020 was about $817,738. Monday 16 November restarts at $1 million. The resulting gain of about 22.29% is an accounting artifact. The original integrity flag missed it. Existing reports should be retained as historical output only.

There are two other reasons to withhold results. The flagship strategy can consult a later month-end snapshot when deciding earlier in the month. The example's training window cannot fit the required lookback on weekday-only data without prior history. Treat all rolling strategy metrics as unverified until the dates, cash linkage, signal history, selection and as-of behavior are tested together. Investigate those issues on a separate ticket. No claims about returns, no restricted inputs and no changes to saved examples in this review.

The risk-target market case uses a separate annual protocol and ledger. Audit Lab uses constructed arrays. Neither calls the rolling simulator.

## Market study

Starting from the published ledger alone, the verifier checked 2,198
observations and reconstructed 2,178 complete volatility windows. Using
the corresponding input and the default seed assumption, the ordered
replay matched 1,999 printed maxima. The 932 ties or exceedances before
rounding give p = 0.4665. The four historical interval endpoints matched
under 999 separate resamples.

A permuted distribution can leave the count unchanged. The new check
compares by draw. A positive score can also round to zero. Treating it as
exact zero rejected valid synthetic input during development. The tests
now preserve the v1 summation order and distinguish a score known to be
zero from one that merely prints that way. For tiny nonconstant spreads
the daily comparison uses a numerical tolerance and reports the limit
on independent verification.

The seed is a hypothesis. The frozen receipt does not name it. No original
market or Audit Lab files, selection thresholds or results changed.
The market remains a retrospective comparison with no established alpha.

## What the reader does

All 16 synthetic edits passed the original validator after the file
hashes were updated. The replay rejected them and accepted the clean
control. The page displays recorded CLI output. It never imports data
or runs a test against a visitor's portfolio.

OpenAI Codex implemented, challenged and documented the additional checks.
Separate Codex reviews reproduced the numerical and accounting issues.
No human approval of these new results is asserted.

## Follow-up on the review of pull request 26

Four more synthetic negative controls passed incorrectly at first. Three
changed a score near zero in both records. One changed the winner of an
apparent tie. The input alone now establishes the winning column and
verifies signed statistics near the floor. The source-free check can
only assess consistency with the reported signs. A separate test rejects
a negative zero where the generator always floors the maximum at positive
zero. The changes leave the published selection result unchanged.
