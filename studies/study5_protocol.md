# Study 5 analysis protocol

Fixed using training dates only. The [calendar](study5_days.csv) is common to all three stocks.
Read TQBR snapshots in local exchange time from 10:10 inclusive to 18:30 exclusive.
Keep partial days. Break the tape at invalid quotes and gaps over 120 seconds.
Never interpolate across those boundaries. Report the surviving count at each horizon.

## Primary measurements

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
