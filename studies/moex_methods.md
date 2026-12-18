# How to read the MOEX results

See the [protocol](#protocol-fixed-before-the-test-days-were-read) below, the [fixed dates](moex_days.csv) and the [aggregate files](../results/study4/).
All prices below use ticks and all volumes use lots. Identifiers, event rows and raw quotes stay local.

## What is observable

The input gives ten price and volume pairs on each side after an update, a signed trade indicator,
size and a single trade price. Timestamps have nine fractional digits. The minimum positive increment
and median interval between updates are reported separately in `days.csv`. The time of exchange matching
and individual fills within a message cannot be recovered. Neither hidden orders nor aggressive IDs
are labelled. A print can summarize several executions. On a buy, walk the preceding asks in ascending
order and compare the next surviving price with the new best ask. Reverse the sign and side for a sell.
Equality uses up the queue. Runs that exceed visible capacity are excluded from the cost comparison.

`source.csv` checks price ordering and positive depth on both sides, using the local KDB directory for
the tick value and the ratio of tick value to price increment for lot size. `days.csv` reports seconds
since midnight. “Full” means the first and last observations are within one minute of the selected
boundaries. It does not certify uninterrupted trading. The records cover the daytime equity book.
The 10:10–18:30 Moscow window excludes the opening, the last ten minutes before 18:40, the closing
auction and any evening trading. There is no futures clearing window in this equity universe.
The feed lacks trading-status flags. Gaps over two minutes separate segments, so a response never
uses a later segment. Short halts and quiet markets cannot reliably be distinguished.

In `audit.csv`, `at_best` compares the single reported price to the old best, `within_tick` compares it
to visible walk VWAP within one tick, and `walk` uses all mechanically predicted sweeps inside depth.
`impact` conditions additionally on seeing displacement and is therefore a selected check. For each
price touched, credit up to the predicted quantity against the observed decrease. The uncredited
fraction of total volume is `residual`. This includes replenishment, aggregation, depth censoring and
possible hidden liquidity. A full order-ID reconstruction and an independent snapshot comparison are
impossible from this export.

## Measurement

* `shape.csv` averages one-second as-of samples within each day, then dates equally. Tick 0 is at
  the best. Depth elasticity uses adjacent log differences of the cumulative queue at depths 1 to 10.
  The spread conversion uses the split's mean spread. `depth_days.csv` divides depth in the first
  five ticks before each sweep by the training mean. `depth_refill.csv` averages daily quantiles and
  reports a thin-book effect on signed one-second quote changes, comparing below-mean with other books
  within the same stock, date, exact print size and initial displacement.
* Each control comes from a half-second grid. Use the last non-trade state at most two seconds old.
  Alternate target times before and after the event at 65% of the allowed window, reflecting at
  the session boundary. Search in time, log spread and log queue size, then check the time limits.
  Reuse is allowed. Discard unmatched pairs and horizons beyond the available record. Long event
  and control windows can overlap, attenuating estimates. They do not identify permanent impact.
* In `curves.csv`, `hit` and `opposite` are signed tick changes. A positive value means a move in
  the direction of the trade. `mid` is their average and `spread` their difference. Subtract the matched
  change first. `raw_mid` and `raw_hit` keep the same pairs before subtraction. An update horizon
  counts all recorded book updates. `q1`, `q2`, `q3` are increasing relative-size groups.
  `isolatedN` requires no other print on either side for N seconds before or after and enough
  distance from session boundaries. Only horizons up to N have that isolation guarantee.
* The fixed band goes from the old best up to, but excluding, the new one. The moving band follows
  the opposite quote. Compute the net shortfall from the initial band volume. If a band extends
  beyond level ten its observation is lost. For the control, use the same width from its own best.
  `D`, `E` and `moving` are ratios of paired sums to the corresponding event sums at that horizon.
  The denominator for E is emptied visible depth, which excludes any partial fill at the surviving
  level. `E_per_print` divides the same shortfall by reported order size. Negative deficits mean
  excess displayed depth. Recovery is one minus the remaining fraction. No clipping is applied.
* `refill.csv` uses every snapshot change over 0–10, 10–100 and 100–1000 ms, adding back estimated
  trades at each price. It reports net displayed lots per second relative to controls, inside the gap
  and in the two ticks beyond. It cannot separate simultaneous additions and cancellations.
  First positive locations use gaps of at least three ticks, a visible addition within one second
  and a unique first price. “Far” is one tick inside the new best. “Partial” compares the first
  addition at the old price with its original queue. For `flow_regression.csv` use the left-end
  state, restrict D to 0–10 and remove stock-day-half-hour means. Score the training slopes on
  within-stratum variation on test dates. This is a conditional association.
* `fits.csv` reports equal-weight errors across 14 log-spaced clock horizons. The curve families
  are exp(−t/p0), (1+t/p0)^(−p1), a mixture of exponentials with time constants p0 and p1 and
  first weight p2, and the same mixture with floor p3. Half-life is the first fitted 50% crossing,
  with infinity when absent within a million seconds. A boundary fit to a negative deficit has
  no physical half-life. `collapse.csv` reports the average across-horizon range of three size
  curves through one second, plus the signed largest-minus-smallest contrast at one second.
  `equal_stock.csv` averages the three stock estimates with synchronized day draws.

## Identification and execution cost

`simulation.csv` checks the displacement classifier. Simulate independent sweeps of 1, 2, 4 and
8 ticks in a piecewise constant book. The latent state decays exactly under each mode with a
0.25 s time constant. Add a small random print in 20% of trials, a diffusing reference with training
one-second volatility and stochastic tick rounding. Send synthetic rows through grouping, sweep
selection, matching and response extraction. Fit each mode's rate to mean displacement by width
through one second. A constant elasticity forces abstention. Vary density from flat through halfway
to the empirical profile. The grid gives tested power points, not a universal detection boundary.
The simulation validates this short-run classifier only. It does not validate long-run controls,
the hidden-volume proxy, the refill regressions or the run-cost experiment.

`run_cost.csv` scores the signed volume-weighted reported price relative to the mid before the run.
For each successive print, forecast half the initial spread plus the incremental integral of impact
over the order, carrying forward the remaining state. M1 uses the training fixed-band exponential,
M2 the displacement exponential. OW holds density at mean top depth. The two-rate version splits
each displacement increment into two decaying states and a constant component. The static forecast
uses cumulative size against the original ladder. `vs_static_bp` is the paired difference in mean
absolute errors. The limited sample caps run volume at the training mean depth in ten ticks to
check extrapolation. These are public order sequences, with no evidence of common ownership.

`schedules.csv` uses the AFS formulas for the projected shifted-power book and both recovery
modes. Costs exclude the initial ask and are in bp of notional. Rule (27) uses the block schedule.
These are model scenarios, with shape and rate refitted together by day. They cannot establish
the savings a trader would realise. Intervals for prediction errors condition on the trained
forecast. All intervals are pointwise, with no adjustment for multiple comparisons.

## Audit trail

The split and analysis rules were written before holdout processing. During verification the lag
check found that half-second control timestamps had been stored as integer seconds. This could
move a control by 0.5 s, including outside the declared window. The final implementation keeps
fractional seconds, enforces both bounds and checks the half-second case in a unit test. The gap
guard also caps stale clock quotes at 120 seconds and measures isolation within each segment.
All days and simulations were rerun with these corrections. No dates, thresholds or model families
were selected on the basis of test error.

The export has four partial dates. On 10 January and 26 February the feed ends early.
On 17 and 18 March it starts late. The only raw rows with nonpositive spread were 3,830 GEMC
updates on 17 March with a zero ask and no trade. The filter excludes them. In `audit.csv`
and `days.csv`, `crossed` counts raw nonpositive spreads, including empty quotes.
In `source.csv`, `crossed` counts retained violations. Incomplete deeper levels also occur
on 17–18 March. The additional [cost](../results/study4/full_day_cost.csv) and
[quote](../results/study4/full_day_curves.csv) checks drop these two test dates and leave the
training calibration fixed. They were added after the coverage audit.

## Protocol, fixed before the test days were read

Fixed using training dates only. The [calendar](moex_days.csv) is common to all three stocks.
Read TQBR snapshots in local exchange time from 10:10 inclusive to 18:30 exclusive.
Keep partial days. Break the tape at invalid quotes and gaps over 120 seconds.
Never interpolate across those boundaries. Report the surviving count at each horizon.

### Primary measurements

* Group equal timestamp and trade direction, compare the pre-group and post-group book.
  For the mechanical check use **all** print groups whose size would exhaust the first queue
  but leave some visible depth. For recovery require both sufficient size and an observed
  outward quote change, with fewer than ten occupied levels lost.
* Measure signed changes using the aggressor's direction. Compare each event with a
  non-trade snapshot of the same symbol and date, 60–900 seconds away, with initial spread
  and hit queue within a factor of two. Use the same price width at the control.
  Compare stricter matching (60–450 seconds, queue factor 1.5), multi-level sweeps,
  one and five seconds of isolation on each side, horizon-specific isolation and same-side
  continuation within one second. Shift anchors by 120–300 seconds as a placebo.
* Report paired differences. Divide total quote displacement by summed initial displacement,
  and summed missing depth by initial visible volume in the emptied band. Report the alternative
  print-volume denominator and the band following the opposite quote. Never turn unobservable
  depth into zero. Size groups are [1,1.5), [1.5,3), [3,infinity) times the initial best queue.
  Use at least 200 observations for a conclusion.
* Weight each training date equally for shape. Estimate by one-second sampling and use
  ten tick bins. For cost, project the mean profile onto the paper's shifted power shape
  by log least squares. Fit exponential, double exponential, shifted power and two-rate
  plus floor curves on the clock grid. Score without refitting on the 20 test dates.
* Do not select a mode without at least 90% correct classifications for **each** simulated
  truth at the measured elasticity, adequate event counts, and a credible empirical fit.
  A nonzero opposite response, a failed placebo or severe band sensitivity rules out a
  structural interpretation. Interpret long-horizon changes as associations only.
* Use same-side runs of at least three prints with gaps at most one second. Require the total
  to fit in the initial ten visible levels. Score mean absolute error per run in bp against
  a static walk of that book. Also report the subset within mean ten-tick training depth.
  Use 100 and 500 lots, 11 slices over 10 and 300 seconds for model-only scenarios.
* Report pointwise 95% percentile intervals over whole trading dates, 999 resamples for
  descriptive measures and scores, 100 refits for half-lives and schedule scenarios.
  For the cross-stock mean draw the same dates for each stock. Do not select by test fit.
