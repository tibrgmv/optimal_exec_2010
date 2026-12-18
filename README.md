# Forecasting the cost of a split order from the pre-trade order book

**How much of the cost of immediately taking displayed liquidity carries over to a sequence of
smaller trades?** We estimate that difference from one order-book snapshot, the trade direction
and an assumed total quantity. The correction helped mainly when executing immediately would
move the average fill more than two ticks beyond the best quote.

On 23 later Moscow Exchange dates, mean absolute forecast error fell **8.8% across three stocks**
(95% day interval 3.9% to 14.8%). This averages the percentage gains for YDEX, SFIN and GEMC
with equal weight. Across all **34,405 runs** the error fell **4.5%**, from 0.388 to 0.371 basis
points. The 10% target for the primary, equal-stock measure was missed. These are reductions in
prediction error. We did not measure execution savings.

![Forecast error reductions and paired day intervals](results/study5/execution/forward.png)

## What changes in the model

[Alfonsi, Fruth and Schied (2010)](https://arxiv.org/abs/0708.1756) derive execution schedules
given a book shape and a resilience law. Our [replication and book diagnostics](REPLICATION.md)
found that the initial visible queues were a stronger cost benchmark than our fitted recovery
models. We keep those queues and estimate the part of the immediate cost that tends to disappear
over a short run. This gives a conditional cost forecast without choosing a recovery mode.

For an order of size Q, walk the actual ten levels. Write W for the volume-weighted distance
of the fills from the best quote in ticks. If s is the spread, the immediate cost from mid is
s/2 + W. The new estimate is

```
predicted cost in ticks = s/2 + clip(W − (1 + W) g(X), 0, W)
```

The correction cannot remove the half spread and leaves orders inside the first queue unchanged.
For example, if the best ask has 10 lots at 101 and the next 10 are at 103, an immediate purchase
of 20 lots averages 102. The adjusted forecast lies between 101 and 102. Actual fills may fall
outside those bounds. The estimator deliberately addresses overestimation by a static walk.

We train one CatBoost median regression on (W − Y)/(1 + W), where Y is the signed realized
average fill relative to the old best. Weighting by 1 + W restores absolute error in ticks.
The ten inputs are W, spread, the first price gap, Q relative to depth at levels 1, 1–3 and
1–10, distance to level 10, queues exhausted, W/(W+s), and fraction of the last touched queue
used. No symbol, absolute price, realized duration, child quantities or subsequent quote enters X.

## The forward test

A run contains at least three consecutive same-direction trade groups separated by at most
one second. Both initial sides must be complete and ordered, and the total size must fit the
displayed side. We use 40 dates for development and 20 for model selection, then refit on all
126,001 eligible runs from 9 January through 11 April 2025. All results below use **14 April
through 20 May 2025**. No refit or symbol-specific normalization was applied to the two new stocks.

| Stock | Test runs | Initial book MAE, bp | Corrected MAE, bp | Reduction, paired 95% interval |
|---|---:|---:|---:|---:|
| YDEX | 27,897 | 0.330 | 0.323 | 2.0% [0.8, 3.4] |
| SFIN | 5,857 | 0.452 | 0.433 | 4.3% [−0.7, 11.1] |
| GEMC | 651 | 2.317 | 1.849 | 20.2% [6.9, 37.2] |
| MTSS, unseen | 12,494 | 0.380 | 0.373 | 1.9% [0.5, 3.8] |
| BANE, unseen | 1,583 | 0.770 | 0.764 | 0.8% [−5.6, 4.5] |

**Where it helps.** In the pre-specified group with W above two ticks, 2,966 runs on the original
stocks, pooled MAE fell from 1.826 to 1.624 bp, or **11.1% [5.7, 16.8]**. For 13,585 runs with
0 < W ≤ 2 the reduction was −0.03% [−0.13, 0.05]. The other 17,854 forecasts were identical by
construction. The difference between the two positive-W groups was 11.1 percentage points
[5.7, 16.9] in a supplementary paired comparison. These subgroup checks are descriptive.
The two-tick boundary was fixed before scoring. It is not a fitted trading rule.

**How much comes from detailed queues?** On the original stocks, pooled MAE was 0.389 bp for
a constant multiplier, 0.385 for a learned recalibration of W alone and 0.381 for the same
learner given W, spread and total size. The full correction beats the three-input control by
2.7% [0.9, 4.9] pooled and 5.6% [0.3, 12.1] with stocks weighted equally.

**Connection to the paper.** A supplementary comparison on exactly the same runs gives pooled
MAE of 0.864 and 0.875 bp for our earlier smooth-book calibrations of Models 1 and 2. Substituting
the actual initial queues into Model 1 brings it down to 0.395. The instantaneous walk scores
0.388, and our correction scores 0.371. The AFS calculations have access to the realized child
sizes and lags. The estimated gain attributable to our correction is the **0.017 bp** difference
from the actual book [0.008, 0.029]. Most of the gap to the smooth models comes from using
current depth. See the [paired comparison](results/study5/execution/reference.csv).

## How far the result travels

* **Dates.** Paired resampling uses 4,999 common date draws. With three-date blocks the primary
  interval is [4.2%, 16.1%]. Pooled error was lower on 19 of 23 days. Dropping any one date
  leaves a pooled gain of 3.7–5.0%. Removing the largest 1% of W per stock leaves 2.5% [0.8, 4.5].
* **Selection.** An earlier spread comparison for 14–28 April influenced the choice of symbols.
  On the remaining 13 dates the equal-stock estimate is 5.6% [−5.7, 11.4] and the pooled estimate
  is 3.2% [0.7, 5.8]. GEMC has relatively few observations and strongly affects the primary result.
* **Transfer.** On MTSS and BANE together, the equal-stock gain is 1.4% [−1.9, 3.4]. The
  14,077 pooled runs improve by 1.7% [0.2, 3.4], mostly reflecting MTSS. The model does not
  reliably beat the three-input control on these stocks. General transfer remains unproven.
* **Interpretation.** These public prints have no parent IDs. We condition on observed total
  size as if it were fixed before trading. The run definition and its total are known retrospectively.
  Informational flow, other traders and selection can explain the correction. It does not identify a
  causal refill rate or provide an optimal schedule. It is unsuitable for extrapolation beyond
  ten levels. The confidence intervals condition on the trained model.

[Protocol](studies/execution_protocol.md) · [Calendar](studies/execution_days.csv) ·
[Forward scores](results/study5/execution/test_scores.csv) ·
[Date totals](results/study5/execution/test_days.csv) ·
[Sensitivity](results/study5/execution/sensitivity.csv) ·
[Replication, assumptions and source audit](REPLICATION.md)

## Reproduce locally

The [input layout](studies/study5_sample.md) is the same for all five symbols. The new dates
are listed in the execution calendar. The local export and model cache are ignored by Git.
The secondary AFS check reads the earlier [calibration](results/study5/calibration.csv).
The primary prediction needs only the initial ten-level snapshot, side and quantity.

```bash
python -m studies.execution_cost prepare fit
python -m studies.execution_cost prepare validation
python -m studies.execution_cost evaluate validation
python -m studies.execution_cost prepare test
python -m studies.execution_cost evaluate test
python -m studies.execution_reference
python -m studies.execution_checks
python -m studies.execution_plot
python -m unittest discover -s tests
```

To score one order with the locally fitted model, supply an array of shape (2, 10, 2) with
asks followed by bids, best first, each row a price in ticks and size in lots.

```python
from catboost import CatBoostRegressor
from afs.execution import FEATURE_CACHE, quote

model = CatBoostRegressor().load_model(str(FEATURE_CACHE / "walk.cbm"))
forecast = quote(model, levels, side=1, quantity=20)  # +1 buy, −1 sell
```

The returned fields are the estimated average price in ticks, cost from mid in bp and
the static comparison in bp. See [the implementation](afs/execution.py).
