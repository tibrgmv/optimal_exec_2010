# One test of a correction to displayed execution cost

The prediction is the volume-weighted price of a short same-side run, conditional on its direction
and total quantity being supplied in advance. The realized quantity is a proxy for a planned order.
The data do not establish that the prints belong to one parent. This test makes no claim about
causal impact, realized savings from a different trading strategy or the optimal schedule.

## Locked before evaluating new dates

* Use the [calendar](execution_days.csv). Develop on the original 40 dates and choose the
  specification using the following 20 dates, already examined in the original experiment.
  Refit once on all 60. Evaluate on all 23 later dates, 14 April–20 May 2025, for YDEX, SFIN
  and GEMC. Historical spread summaries for 14–28 April influenced the original symbol selection.
  Show 29 April onward separately. Check transfer on MTSS and BANE on the same 23 dates, with no
  training on either stock. File conversion is local and independent of fitting.
* Use the existing time window and grouping. Require three or more consecutive same-side groups,
  at most a second apart. Require a complete, ordered initial book on both sides and sufficient
  displayed depth for the entire quantity. Include runs that do not exhaust the first queue.
  Use the same observations for every predictor. Report all eligible counts and all exclusions.
* The baseline pays half the spread plus W, the average distance beyond the best price when
  walking the ten levels for the full quantity. Predict a reduction in W from ten initial-book
  features, bounded between zero and W. The spread is always paid. No future child size, price,
  timestamp, duration, count, symbol, calendar time or subsequent state enters this forecast.
  Use a pooled CatBoost conditional median, 350 trees of depth 7, learning rate 0.09, seed 31.
  Target (W − observed excess cost)/(1 + W), weight 1 + W, in ticks. Choices reflect validation
  comparisons of scaling, clipping, tree counts and richer inputs including order-flow histories.
* Controls include the best common proportional multiplier under training absolute tick error,
  a recalibration using W alone and the same learner using only W, total quantity and spread.
  Both learned controls use the same clipping and training recipe. A half-spread-only estimate
  measures the value of the ladder itself.
* Primary statistic is the arithmetic mean across the three original stocks of their percentage
  reductions in mean absolute error in bp of initial mid. Positive indicates lower error.
  The practical target is 10% or more. Require a positive lower bound of the paired 95% day
  interval to claim an improvement. Report the pooled per-run result alongside it. Do not
  present a stock-average gain as the gain on every stock. To credit detailed book geometry,
  also compare against the three-input control.
* Use 4,999 synchronized paired date bootstrap draws and a sensitivity with circular blocks of
  three adjacent trading dates. Report transfer separately, without selecting stocks. Check
  side, runs above/below one second, removal of each stock's largest 1% of W, loss capped at
  10 bp, quantity-weighted absolute error, and W equal to zero, up to 2 or above 2 ticks.
  These secondary intervals are descriptive. No tuning on the test sample.
