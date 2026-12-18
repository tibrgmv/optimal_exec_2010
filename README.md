# Optimal execution in a limit order book with a general shape

A replication and extension of Alfonsi, Fruth & Schied (2010), *Optimal execution strategies in limit order books
with general shape functions*, Quantitative Finance 10(2) ([arXiv 0708.1756](paper/0708.1756v3.pdf)).

**The paper.** You must buy X₀ shares by time T in N+1 market orders. Each order eats into the book and pushes the
price up; between orders the book refills at rate ρ. The book has an arbitrary density f(x) of shares at distance x
from the best ask, so impact is nonlinear. "Refills" can mean two things: the eaten volume E decays exponentially
(Model 1) or the price displacement D decays exponentially (Model 2). In both, the optimal strategy is: one block
at the start, equal trades that consume exactly what has refilled, one block at the end. The paper concludes that
the strategy is robust to the shape and to the model.

**What we did.** The paper has no code; we rebuilt it from the formulas (about 120 lines). Study 1 checks the
paper; Studies 2–3 extend it inside the model; Study 4 takes it to public crypto data.

| | Result |
|---|---|
| 1. Theorems 4.1 and 5.1 | Hold: they match a numerical optimiser that is free to sell, to 0.001 share on orders of 10,000 |
| 1. Corollaries 6.1, 6.4, Remarks 4.4, 5.6, 7.1, Figures 3–4 | Reproduce |
| 1. Proposition 6.2 with permanent impact | Reproduces only if D is the temporary part of the impact, not D as defined in (28) |
| 1. Example 5.5 | Confirmed, and neither strategy named there is optimal: 14.08 and 9.33 against 8.29 |
| **2. Power-law books** | **Models 1 and 2 are the same model. Strategy and cost in closed form, including the square-root law** |
| **3. Robustness, measured** | **The schedule hardly matters (≤ 0.2% of cost); the cost forecast does (up to 2.5× between models)** |
| 4. Model 1 or Model 2, on BTC, ETH, SOL trades | Inconclusive: trade data without the book cannot separate them (under 1 point of R²) |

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

So the paper's robustness holds for the schedule and not for the cost. A desk can trade the shape-free rule (27)
and lose nothing measurable; what it cannot do without a calibrated shape and recovery rate is say what the
order will cost, or how large an order is worth sending.

![](results/study3/robustness.png)

Tables: [results/study3/](results/study3/).

## 4. Model 1 or Model 2? Public crypto data

**This study does not test the paper's model, and its conclusions should not be relied on.** Its weaknesses:

1. No order book was observed, only 1-second candles (last price, taker buy and sell volume). Book shape and
   book recovery were never measured; a response of price to aggregate flow was fitted instead.
2. Public flow is autocorrelated and reacts to price, so the fit mixes impact with the flow's own predictability.
3. The fitted response is close to a power law, where Models 1 and 2 are the same model (Study 2). The comparison
   had almost no power: "no difference" means "cannot tell".
4. Price is the last trade, not the mid-quote, which ties trade sign and price mechanically within a bar.
5. The fitted half-life grows with the horizon. Endogenous flow produces that too, so it is not a measurement of
   recovery.
6. One regime (two months, three liquid coins), no check on simulated data that the method recovers a known truth.

The test that can answer the question needs order-book data. Its full specification, written for whoever runs it
on Moscow Exchange data, is in [studies/study5_moex_brief.md](studies/study5_moex_brief.md).

What was done, for the record. Study 2 says the two recovery modes differ only where impact is not a pure power
law. We fitted both on Binance spot BTC, ETH and SOL, September–October 2026, in 10-second bars of price and signed taker volume. Both models are
driven by the same public order flow and scored on how well the change of model impact explains the price change
over 10 s, 1 min, 5 min and 30 min. The shape is linear below a volume E₀ and a power c above, so it can bend
away from a power law if the data ask for it. Parameters are chosen on 50 days and scored on the other 10, six
times.

- **A concave response fits better than a linear one.** At 10 s a power law with c = 0.6 explains 25% of BTC price variance against 18% for
  linear impact (ETH 21% against 12%, SOL 22% against 15%). For BTC and SOL the gap shrinks to under 1 point at 30 min,
  where the fitted c is 0.85–0.9.
- **The data stay close to a power law.** Letting the shape bend adds 1 point or less.
- **The fit does not separate the modes.** Model 2 is ahead at 10 s on all three coins, by 0.3–0.6 points
  (t = 1.8, 2.9, 4.5 over 60 days). At 1 min it is ahead on ETH only; at 5 min SOL favours Model 1
  (−0.2 points, t = −2.4) and nothing else is reliable. That is less than a tenth of what concavity adds.
- **The fitted recovery time is not stable.** The fitted half-life is 30 s at the 10 s horizon, 2 min at 1 min, 5–23 min
  at 5 min and 45 min–4 h at 30 min. The BTC model fitted at 10 s explains 2% at 30 min, where the best fit
  explains 32%. Two recovery times fitted to all horizons at once add 0.4–3 points at short horizons and do not close
  the gap.

What this supports: with flow and price alone the two modes cannot be separated, as Study 2 predicts for a
near-power-law response. It does not show that the modes are the same in the book. The drift of the fitted
half-life with the horizon is also what endogenous, autocorrelated flow would produce, so it is a hint that one
recovery rate is too few, not a measurement of recovery.

![](results/study4/recovery_mode.png)

ETH at 5 and 30 min is unstable out of sample (25% in sample, 1–24% out), so it is left out of the left panel.
Tables: [results/study4/](results/study4/).

---

## Where a real contribution is left

The theory after 2010 is largely done: irregular trading times and price manipulation (Alfonsi–Schied 2010),
general recovery in continuous time (Predoiu–Shaikhet–Shreve 2011), time-varying and stochastic liquidity
(Fruth–Schöneborn–Urusov 2014, 2019), and Model 1 with a power-law shape, alpha signals and CFM metaorder data
(Hey, Mastromatteo, Muhle-Karbe, Webster 2023; Hey, Bouchaud et al. 2023). What we found open:

1. **Recovery on several time scales, with a general shape.** Study 4 hints that one recovery rate is too few
   (and the propagator literature says so with better data); the cost of a multi-hour order depends on it. Non-exponential decay is solved for
   linear impact (Gatheral–Schied–Slynko 2012); for concave impact Hey et al. mention several time scales as an
   extension. An execution schedule and cost formula for a concave book with two or three recovery rates,
   calibrated as in Study 4, would be directly usable.
2. **Pre-trade cost for a liquidation.** The published misspecification formulas cover alpha-driven trading and
   give zero for a fixed-size order. Study 2's cost formula and Study 3's tables are the liquidation counterpart;
   they need the recovery rate at the order's own horizon, which Study 4 shows how to fit.
3. **Which recovery mode is true, and whether the book recovers as the paper says at all: open.** Study 4 cannot
   tell. The direct test on order-book data is specified in
   [studies/study5_moex_brief.md](studies/study5_moex_brief.md).
4. **Books outside the theorems.** Real books have gaps and walls, where h₁ or h₂ is not one-to-one
   (Example 5.5). The optimum keeps its form in our one example but the paper's equation no longer finds it.

## Limits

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
studies/        one script per study; study5_moex_brief.md is the task for the order-book test
results/studyN/ tables (.csv) and figures (.png)
tests/          reductions to the paper's formulas
paper/          the paper
```
