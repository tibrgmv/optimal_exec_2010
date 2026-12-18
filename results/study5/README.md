# Study 5 in detail: does the book behave as the paper says?

[Back to the report](../../README.md)

**The visible queues predict the immediate price step well. Both sides of the book then move.**
The strongest cost forecast in this sample comes from walking the initial ten levels, before fitting
a recovery law. Which variable recovers exponentially remains unresolved.

We used 113,452,825 daytime updates on 60 common dates from 9 January to 11 April 2025.
The first 40 dates set the method and parameters. The last 20 contain 124,254 observed sweeps,
122,449 with matched controls. In stock order YDEX, SFIN, GEMC the price increments were
₽0.50, ₽0.20, ₽0.10 per share, one share per lot. Mean test spreads were 1.86, 4.09 and
16.90 ticks. Four dates are partial. Intervals below are 95% whole-day bootstrap intervals.

| Assumption of the paper | Verdict | Measurement on held-out days |
|---|---|---|
| Impact is F⁻¹(E₀) from the standing book | Holds approximately | Exact next quote for 97.7% [97.3, 98.1], 97.5% [96.5, 98.5], 97.6% [95.9, 99.0] of 94,576, 27,674 and 4,427 predicted sweeps within visible depth |
| Shape f is constant in time | Fails | YDEX pre-sweep five-tick depth, relative to its training mean, has daily 10th and 90th percentiles averaging 0.089 [0.079, 0.101] and 1.21 [1.04, 1.41] |
| The opposite side stays put | Fails | Signed opposite quote at 1 ms moves 0.62 [0.60, 0.66], 1.07 [0.98, 1.18] and 4.28 [3.56, 4.99] ticks |
| Recovery is complete | Cannot tell | Mid after 30 min is 1.63 [−0.12, 3.93], 0.49 [−0.86, 1.72] and 1.23 [−0.70, 3.34] ticks above the matched change in trade direction |
| One exponential describes recovery | Fails as a description | On SFIN, displacement at 1 s is 1.15 [1.07, 1.21] times the initial move. A positive decay cannot exceed 1. The fixed-band volume deficit at 60 s is −0.52 [−0.78, −0.28] |
| Recovery rate is independent of size | Cannot tell structurally | Large minus small D/D₀ at 1 s is −0.46 [−0.53, −0.37], −0.35 [−0.41, −0.28] and −0.06 [−0.21, 0.09]. Size curves differ, but continuation and selection also matter |
| Model 1 or Model 2 | Cannot tell | At 1 s the YDEX deficit is 0.67 [0.62, 0.73] in the fixed band and −1.34 in the moving band. Even the fixed-band placebo is −0.24 [−0.30, −0.19] |
| Refill starts at the far end at full density | Fails as a strict rule | First visible increase at the far tick in 82.5% [80.5, 85.6], 77.7% [75.1, 80.3], 77.9% [71.5, 83.2] of 10,261, 4,827 and 1,209 classifiable gaps. On YDEX, 43% [39, 47] of first increases at the old best restore only part of its queue |
| Calibrated models improve the cost forecast | Fails on the full run sample | Model 1 increases mean absolute error by 0.34 [0.29, 0.40], 0.81 [0.70, 0.93] and 9.37 [1.30, 26.52] bp relative to the initial book. The GEMC result is sensitive to extrapolation |

### What the snapshots establish

The [book checks](audit.csv) distinguish the size-implied move from the selected sample in which
the quote actually moves. A single reported trade price equals the previous best in 95.2%, 92.8% and 89.0%
of groups. Within visible depth, 99.9%, 99.7% and 99.3% are within one tick of the implied average price.
Displayed depletion leaves 9.2%, 12.5% and 17.3% of volume unexplained. This is not an iceberg estimate.
We have post-update snapshots and signed prints, without individual order messages. No retained top quotes
cross. The [coverage audit](../../studies/study5_methods.md#audit-trail) details missing quotes and partial days.

Average depth increases from 178 to 264 lots over the first ten YDEX ticks and falls from 51 to 21 on GEMC.
At the same print size and initial displacement, a thin book adds 0.76 [0.66, 0.85] ticks to the YDEX
one-second move and 0.97 [0.60, 1.33] on SFIN. GEMC is inconclusive at −0.43 [−3.14, 1.51].

![](shape.png)

### Both quotes move

The 1 ms opposite-side result survives multi-level sweeps, stricter controls and five seconds of
isolation. In the isolated subset the estimates are 0.64, 0.89 and 2.66 ticks. The shifted-event
intervals at 1 ms all include zero. The [equal-stock estimate](equal_stock.csv) is
1.99 [1.75, 2.23] ticks. Restricting to [18 full test dates](full_day_curves.csv)
gives 0.63, 1.06 and 4.31 ticks separately. These are associations with public sweeps.

![](recovery.png)

At 1 s, the YDEX mid moves 2.23 ticks with another same-side print within a second and 1.11 without.
At 30 min, controls reduce the unadjusted mid changes from 3.82, 3.16, 3.74 to 1.63, 0.49, 1.23 ticks.
The windows can overlap and the placebo fails at longer horizons. Neither a permanent component nor
complete recovery is established. Negative volume deficits mean more displayed depth than the baseline.

**Can the test distinguish the modes?** In [synthetic tapes](simulation.csv), the
smallest tested counts with at least 18 of 20 correct trials for each mode at the measured elasticity
ranges (0.198, 0.162, 0.303) were 1,000, 4,000 and 200 events. At half strength the smallest passing
ranges were 0.079 for SFIN at 4,000 and 0.169 for GEMC at 1,000. YDEX at 0.093 failed through 4,000.
The flat power-law control always abstained. This checks short-horizon displacement identification under
the simulated noise. The real curves violate the common assumptions of both modes.

[Single-exponential fits](fits.csv) give displacement half-lives of 364, 1,240 and
901 seconds against 9.22, 4.91 and 0.47 seconds for fixed-band volume. Treat these as fit parameters.
Two exponentials lower test volume RMSE by only 0.011 and 0.009 on YDEX and SFIN, with no clear
improvement on GEMC. In the first 10 ms, D·f(D) explains 7.1% [3.8, 10.5] of YDEX within-stratum
refill variation out of sample and E explains 4.0% [2.8, 5.4]. From 100 ms to 1 s both are below
0.5% on YDEX. The [flow regressions](flow_regression.csv) give no consistent winner.

![](sizes.png)

### Does the model predict cost?

We observed 55,223 eligible runs of at least three same-side prints with gaps up to one second.
These are proxies for split orders. Each forecast starts from the pre-run mid and half spread.
The benchmark walks the actual initial queues. The comparison is indirect and uses reported prices.

| Mean absolute error in bp | Runs | Initial book | Block | Model 1 | Model 2 | Two rates + floor |
|---|---:|---:|---:|---:|---:|---:|
| YDEX | 49,369 | 0.38 | 0.73 | 0.72 | 0.73 | 0.73 |
| SFIN | 5,361 | 0.87 | 1.74 | 1.68 | 1.70 | 1.70 |
| GEMC | 493 | 2.42 | 3.39 | 11.79 | 13.03 | 13.01 |

The ranking survives removal of the two partial test days. On the 422 GEMC runs within mean
ten-tick depth, Model 1's excess error falls to 0.24 [−0.51, 1.31] bp. Large extrapolations
drive much of that stock's loss. See [all scores](run_cost.csv) and
[full days](full_day_cost.csv).

Across [24 model scenarios](schedules.csv), rule (27) costs at most 0.004 bp more
than the optimum. Equal slices cost up to 0.40 bp more. In every case the difference is smaller
than the width of the optimum's 95% calibration interval. This compares model costs only.

[Protocol](../../studies/study5_protocol.md) · [Measurement details](../../studies/study5_methods.md) ·
[All horizons and sample sizes](curves.csv)

## Run

Link the local export as `data/moex` first ([input layout](../../studies/study5_sample.md)).

```
python -m studies.study5_moex prepare --split train
python -m studies.study5_moex simulate
python -m studies.study5_moex prepare --split holdout
python -m studies.study5_moex step4      # includes steps 0-3
python -m studies.moex_complete          # repeat on full test days only
python -m studies.moex_source /path/to/KDB   # optional metadata checks
```
