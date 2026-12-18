# Optimal execution in a limit order book with a general shape

> This appendix preserves the original replication and exploratory analysis. The
> [main forecast test](README.md) uses the original holdout for model selection and evaluates
> the resulting model on later dates.

A replication and extension of Alfonsi, Fruth & Schied (2010), *Optimal execution strategies in limit order books
with general shape functions*, Quantitative Finance 10(2) ([arXiv 0708.1756](paper/0708.1756v3.pdf)).

**The paper.** You must buy X₀ shares by time T in N+1 market orders. Each order eats into the book and pushes the
price up; between orders the book refills at rate ρ. The book has an arbitrary density f(x) of shares at distance x
from the best ask, so impact is nonlinear. "Refills" can mean two things: the eaten volume E decays exponentially
(Model 1) or the price displacement D decays exponentially (Model 2). In both, the optimal strategy is: one block
at the start, equal trades that consume exactly what has refilled, one block at the end. The paper concludes that
the strategy is robust to the shape and to the model.

**What we did.** The paper has no code; we rebuilt it from the formulas (about 120 lines). Study 1 checks the
paper; Studies 2–3 extend it inside the model; Study 4 uses public crypto data. Study 5 tests the assumptions directly on MOEX snapshots.

| | Result |
|---|---|
| 1. Theorems 4.1 and 5.1 | Hold: they match a numerical optimiser that is free to sell, to 0.001 share on orders of 10,000 |
| 1. Corollaries 6.1, 6.4, Remarks 4.4, 5.6, 7.1, Figures 3–4 | Reproduce |
| 1. Proposition 6.2 with permanent impact | Reproduces only if D is the temporary part of the impact, not D as defined in (28) |
| 1. Example 5.5 | Confirmed, and neither strategy named there is optimal: 14.08 and 9.33 against 8.29 |
| **2. Power-law books** | **Models 1 and 2 are the same model. Strategy and cost in closed form, including the square-root law** |
| **3. Robustness, measured** | **The schedule hardly matters (≤ 0.2% of cost); the cost forecast does (up to 2.5× between models)** |
| 4. Model 1 or Model 2, on BTC, ETH, SOL trades | Inconclusive: trade data without the book cannot separate them (under 1 point of R²) |
| 5. MOEX order books | The opposite quote moves. The initial visible ladder predicts run cost better than either fitted recovery mode. |

---

## 1. Does the paper reproduce?

Setting of Figure 4: X₀ = 100,000, q = 5,000, ρ = 20, T = 1, N = 10, shapes f(x) = q/(1+|x|)^α.

- Theorems 4.1 and 5.1 give the same strategy as a BFGS search over all strategies with Σξ = X₀, for
  α = −2, −1, 0, 0.5, 1 in both models.
- The Obizhaeva–Wang recursion (31)–(33) returns the closed form (27) for any permanent impact λ, as Corollary 6.4
  says. It does so when the state D in (31) is the decaying part κΣe^(−ρ(t−t_k))ξ_k. With D from (28), which adds
  λΣξ_k, the recursion gives a different strategy for λ > 0. The paper's proof in Section D also uses the
  decaying part (D = aκξ₀).
- Example 5.5 (a shape where Theorem 5.1 does not apply): equation (21) then has several roots. The root 7/2
  costs 14.08, the paper's alternative 9.33, the best strategy our optimiser finds, (2.22, 1.02, …, 1.02, 3.17), costs 8.29. It
  still has the block–equal–block form.

![](results/study1/figure4.png)

All checks: [results/study1/checks.csv](results/study1/checks.csv).

## 2. Power-law books: one model, one formula

Take f(x) = q|x|^k, so that an order of size E moves the price by D = c·E^δ with δ = 1/(k+1). δ = 1 is the block
book of Obizhaeva–Wang; δ = 1/2 is the square-root law that metaorder data support. Here f(0) = 0, which the
paper excludes, but Theorem 4.1's equation still has one root and the numerical optimiser agrees with it.

**Models 1 and 2 coincide.** If E decays at rate ρ, then D = c·E^δ decays at rate δρ. So Model 1 with ρ is Model 2
with δρ, trade by trade. The paper compares the two models at the same ρ (Figure 4), which for these books means
comparing two different recovery speeds.

**Closed form.** With a = e^(−ρτ) and K = ((1 − a^(1+δ))/(1 − a))^(1/δ):

- first trade ξ₀ = X₀ / (N(1−a) + K), middle trades (1−a)ξ₀, last trade (K − a)ξ₀
- cost = (cost of buying X₀ in one block) × (K / (N(1−a) + K))^δ

In continuous time K = (1+δ)^(1/δ): first block X₀/(ρT + K), rate ρξ₀, last block (K−1)ξ₀, and

  cost = c·X₀^(1+δ) / (ρT + (1+δ)^(1/δ))^δ

For δ = 1 this is Corollary 6.1 (K = 2, equal blocks). For the square-root law K = 2.25: the last block is 1.25
times the first, and cost falls as (ρT)^(−1/2), not (ρT)^(−1). Splitting an order helps much less under concave
impact.

![](results/study2/power_law.png)

Checks against Theorem 4.1, Theorem 5.1 at rate δρ, and the numerical optimum:
[results/study2/closed_form.csv](results/study2/closed_form.csv).

## 3. How robust is "robust"?

The paper shows that optimal strategies look alike across shapes. We measure what a wrong choice costs.

**The schedule.** In the paper's setting, as extra cost over the optimum:

| Trade this instead of the optimum | Extra cost |
|---|---|
| Block-book rule (27), which needs no shape at all | 0.00–0.19% |
| The other model's optimum | 0.00–0.15% (11% in Model 1 at α = 1) |
| Optimum for ρ twice too large / twice too small | up to 0.6% / up to 5% |
| N+1 equal trades | 0.00–0.8% |

Model 2 at α = 1 is the exception: 11–21%, and 5× the cost if ρ is taken half its value. There F⁻¹ is
exponential: the first block moves the price by 13 units, against 2 in the block book.

With near-continuous trading (N = 200) and power-law books, TWAP without the two blocks costs at most 13.6% extra
for linear impact, 6.2% for square-root, 3.6% for δ = 0.3; the worst case is ρT ≈ 2–3. The block-book rule stays
within 0.16% everywhere.

**The forecast.** The same order costs 0.57 to 6.7 per share depending on α and the model: a factor of 12 across
shapes, and 2.5 between Models 1 and 2 at α = 1.

In these numerical examples, the shape-free rule (27) incurs little additional model cost.
The forecast cost itself depends strongly on the assumed shape and recovery rate.
These calculations do not establish the performance of a live trading strategy.

![](results/study3/robustness.png)

Tables: [results/study3/](results/study3/).

## 4. Model 1 or Model 2? Public crypto data

Public Binance trades alone could not distinguish the modes in [Study 4](results/study4/).
[Study 5](#5-does-the-book-behave-as-the-paper-says-moex) measures both quotes and displayed depth directly on MOEX.

---

## 5. Does the book behave as the paper says? MOEX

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

The [book checks](results/study5/audit.csv) distinguish the size-implied move from the selected sample in which
the quote actually moves. A single reported trade price equals the previous best in 95.2%, 92.8% and 89.0%
of groups. Within visible depth, 99.9%, 99.7% and 99.3% are within one tick of the implied average price.
Displayed depletion leaves 9.2%, 12.5% and 17.3% of volume unexplained. This is not an iceberg estimate.
We have post-update snapshots and signed prints, without individual order messages. No retained top quotes
cross. The [coverage audit](studies/study5_methods.md#audit-trail) details missing quotes and partial days.

Average depth increases from 178 to 264 lots over the first ten YDEX ticks and falls from 51 to 21 on GEMC.
At the same print size and initial displacement, a thin book adds 0.76 [0.66, 0.85] ticks to the YDEX
one-second move and 0.97 [0.60, 1.33] on SFIN. GEMC is inconclusive at −0.43 [−3.14, 1.51].

![](results/study5/shape.png)

### Both quotes move

The 1 ms opposite-side result survives multi-level sweeps, stricter controls and five seconds of
isolation. In the isolated subset the estimates are 0.64, 0.89 and 2.66 ticks. The shifted-event
intervals at 1 ms all include zero. The [equal-stock estimate](results/study5/equal_stock.csv) is
1.99 [1.75, 2.23] ticks. Restricting to [18 full test dates](results/study5/full_day_curves.csv)
gives 0.63, 1.06 and 4.31 ticks separately. These are associations with public sweeps.

![](results/study5/recovery.png)

At 1 s, the YDEX mid moves 2.23 ticks with another same-side print within a second and 1.11 without.
At 30 min, controls reduce the unadjusted mid changes from 3.82, 3.16, 3.74 to 1.63, 0.49, 1.23 ticks.
The windows can overlap and the placebo fails at longer horizons. Neither a permanent component nor
complete recovery is established. Negative volume deficits mean more displayed depth than the baseline.

**Can the test distinguish the modes?** In [synthetic tapes](results/study5/simulation.csv), the
smallest tested counts with at least 18 of 20 correct trials for each mode at the measured elasticity
ranges (0.198, 0.162, 0.303) were 1,000, 4,000 and 200 events. At half strength the smallest passing
ranges were 0.079 for SFIN at 4,000 and 0.169 for GEMC at 1,000. YDEX at 0.093 failed through 4,000.
The flat power-law control always abstained. This checks short-horizon displacement identification under
the simulated noise. The real curves violate the common assumptions of both modes.

[Single-exponential fits](results/study5/fits.csv) give displacement half-lives of 364, 1,240 and
901 seconds against 9.22, 4.91 and 0.47 seconds for fixed-band volume. Treat these as fit parameters.
Two exponentials lower test volume RMSE by only 0.011 and 0.009 on YDEX and SFIN, with no clear
improvement on GEMC. In the first 10 ms, D·f(D) explains 7.1% [3.8, 10.5] of YDEX within-stratum
refill variation out of sample and E explains 4.0% [2.8, 5.4]. From 100 ms to 1 s both are below
0.5% on YDEX. The [flow regressions](results/study5/flow_regression.csv) give no consistent winner.

![](results/study5/sizes.png)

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
drive much of that stock's loss. See [all scores](results/study5/run_cost.csv) and
[full days](results/study5/full_day_cost.csv).

Across [24 model scenarios](results/study5/schedules.csv), rule (27) costs at most 0.004 bp more
than the optimum. Equal slices cost up to 0.40 bp more. In every case the difference is smaller
than the width of the optimum's 95% calibration interval. This compares model costs only.

[Protocol](studies/study5_protocol.md) · [Measurement details](studies/study5_methods.md) ·
[All horizons and sample sizes](results/study5/curves.csv) · [All tables and figures](results/study5/)

---

## Where a real contribution is left

The theory after 2010 is largely done: irregular trading times and price manipulation (Alfonsi–Schied 2010),
general recovery in continuous time (Predoiu–Shaikhet–Shreve 2011), time-varying and stochastic liquidity
(Fruth–Schöneborn–Urusov 2014, 2019), and Model 1 with a power-law shape, alpha signals and CFM metaorder data
(Hey, Mastromatteo, Muhle-Karbe, Webster 2023; Hey, Bouchaud et al. 2023). What we found open:

1. **Recovery on several time scales, with a general shape.** A useful extension would let the opposite
   quote and resting queues move together. Estimate it on data with independent controls and parent IDs.
   A better fit to a single average curve cannot resolve these selection effects.
2. **Pre-trade cost for a liquidation.** Compare a state-dependent book with the actual visible ladder
   at order arrival, on known parent orders. The schedule comparison in Studies 2–3 is model conditional.
3. **Which recovery mode is true?** Study 5 exposes violations of assumptions shared by both modes.
   A cleaner test needs order-level messages and exogenous timing, with a power check on the observed depths.
4. **Books outside the theorems.** Real books have gaps and walls, where h₁ or h₂ is not one-to-one
   (Example 5.5). The optimum keeps its form in our one example but the paper's equation no longer finds it.

## Limits

Study 5 uses ten levels, grouped public prints and a single equity venue. Controls can share part of
the event window. The placebo and the choice of volume band matter. Historical marks do not identify
the causal effect or optimal cost of submitting our own order.

Studies 1–3 are computed inside the model. Study 4 uses public trades, not our own orders: public flow is partly a
reaction to price, so its fitted impact overstates what an order of ours would cause, and two months of three
liquid coins is one regime. Prices are last trades, not mid-quotes; for SOL one tick is 0.5 bp, which may add
spurious concavity at 10 s. Risk-neutral trader, no permanent impact beyond Corollary 6.4,
constant shape and ρ. We read Hey, Bouchaud et al. (2023) in
full but could not access its companion paper, so the closed form in Study 2 may already be in it; check before
claiming it as new.

## Run

```
pip install -r requirements.txt
python -m studies.study1_reproduce      # 15 s
python -m studies.study2_power_law      # 5 s
python -m studies.study3_robustness     # 10 s
python tests/test_afs.py
python -m unittest discover -s tests -p test_book.py

# Study 5 is offline. Link the local export as data/moex first.
python -m studies.study5_moex prepare --split train
python -m studies.study5_moex simulate
python -m studies.study5_moex prepare --split holdout
python -m studies.study5_moex step4  # includes step0, step1, step2 and step3
python -m studies.moex_complete  # repeat on full test days only
python -m unittest discover -s tests -p test_moex_results.py
python -m studies.moex_source /path/to/KDB  # optional independent metadata and level checks

python -m afs.data                                        # download 433 MB from data.binance.vision
python -m studies.study4_recovery_mode fit BTCUSDT        # 1 min each; also ETHUSDT, SOLUSDT
python -m studies.study4_recovery_mode table
python -m studies.study4_recovery_mode timescales BTCUSDT # 1 min each
python -m studies.study4_recovery_mode timescales-table
python -m studies.study4_recovery_mode plot
```

## Layout

```
afs/core.py     shapes, cost, Theorems 4.1 and 5.1, Corollary 6.1, Obizhaeva-Wang recursion, numerical optimiser
afs/impact.py   both recovery modes driven by a stream of public order flow (Study 4)
afs/data.py     download Binance 1-second bars, build 10-second bars
afs/style.py    chart style
afs/book.py     read MOEX snapshots, group prints, match controls and track visible depth
studies/        one script per study; study5_moex_brief.md is the task for the order-book test
results/studyN/ tables (.csv) and figures (.png)
tests/          reductions to the paper's formulas
paper/          the paper
```
