# Optimal execution in a limit order book with a general shape

A replication, extension and empirical test of Alfonsi, Fruth & Schied (2010), *Optimal execution strategies in
limit order books with general shape functions*, Quantitative Finance 10(2)
([arXiv 0708.1756](paper/0708.1756v3.pdf)).

**The paper.** Buy X₀ shares by time T in N+1 market orders. Each order eats into the book and pushes the price
up; between orders the book refills at rate ρ. The book has an arbitrary density f(x) of shares at distance x from
the best ask. "Refills" means either that the eaten volume decays exponentially (Model 1) or that the price
displacement does (Model 2). In both, the optimum is a block, then equal trades, then a block.

**What we did.** Rebuilt the paper from its formulas (120 lines), extended it inside the model, then checked its
assumptions on Moscow Exchange order books.

| | Result |
|---|---|
| 1. Theorems, corollaries, figures | Reproduce. Two corrections to the paper's text |
| **2. Power-law books** | **Models 1 and 2 are the same model. Strategy and cost in closed form** |
| **3. Robustness, measured** | **The schedule hardly matters (≤ 0.2% of cost). The cost forecast does (up to 2.5× between models)** |
| 4. Model 1 or 2, crypto trades | Inconclusive. Trade data without the book cannot tell |
| **5. Assumptions, MOEX books** | **For a minute after a sweep the price does not come back; the other side of the book follows it. The book's shape is not constant** |
| 6. Cost forecast, MOEX | The book you see beats a calibrated model by 2×. A learned correction adds 4.5% |

---

## 1. Does the paper reproduce?

Yes. Setting of Figure 4: X₀ = 100,000, q = 5,000, ρ = 20, T = 1, N = 10, shapes f(x) = q/(1+|x|)^α.

- Theorems 4.1 and 5.1 match a numerical search over all strategies to 0.001 share, for five shapes in both models.
- Proposition 6.2 (permanent impact) reproduces only if the state D is the decaying part of the impact, not D as
  defined in the paper's equation (28).
- Example 5.5: neither strategy named in the paper is optimal. They cost 14.08 and 9.33; the optimum costs 8.29.

![](results/study1/figure4.png)

[All checks](results/study1/checks.csv)

## 2. Power-law books: one model, one formula

Take f(x) = q|x|^k, so an order of size E moves the price by c·E^δ with δ = 1/(k+1). δ = 1 is the block book,
δ = 1/2 the square-root law.

**The two models coincide.** If volume decays at rate ρ, displacement decays at rate δρ. The paper compares them at
the same ρ, which for these books compares two different recovery speeds.

**Closed form.** With a = e^(−ρτ) and K = ((1 − a^(1+δ))/(1 − a))^(1/δ):

- first trade ξ₀ = X₀ / (N(1−a) + K), middle trades (1−a)ξ₀, last trade (K − a)ξ₀
- cost = (cost of one block) × (K / (N(1−a) + K))^δ
- continuous time: cost = c·X₀^(1+δ) / (ρT + (1+δ)^(1/δ))^δ

Under the square-root law the last block is 1.25 times the first, and cost falls as (ρT)^(−1/2), not (ρT)^(−1):
splitting an order helps much less under concave impact.

![](results/study2/power_law.png)

[Checks against both theorems and the numerical optimum](results/study2/closed_form.csv)

## 3. How robust is "robust"?

The paper shows that optimal strategies look alike across shapes. We measured what a wrong choice costs.

| Trade this instead of the optimum | Extra cost |
|---|---|
| Block-book rule, which needs no shape at all | 0.00–0.19% |
| The other model's optimum | 0.00–0.15% (11% in one corner case) |
| Optimum for ρ twice too large / too small | up to 0.6% / up to 5% |
| N+1 equal trades | 0.00–0.8% |

The **forecast** is another matter: the same order costs 0.57 to 6.7 per share depending on shape and model.
What you need to know is the cost, not the schedule.

![](results/study3/robustness.png)

[Tables](results/study3/)

## 4. Model 1 or Model 2? Crypto trades

Inconclusive. Two months of Binance trades for BTC, ETH and SOL, without the order book, separate the two models by
under 1 point of R². [Results](results/study4/) are kept for the record and should not be relied on.

---

## 5. Does a real book behave as the paper says?

Ten-level MOEX order-book snapshots for YDEX, SFIN and GEMC, 113 million updates on 60 days, January–April 2025.
Method fixed on the first 40 days; everything below is from the last 20. An event is a market order that removes
at least one price level: 124,254 of them, each compared with a quiet moment of the same day, spread and queue.

| Assumption of the paper | Verdict | Evidence |
|---|---|---|
| Immediate impact is read off the standing book | **Holds** | New best quote predicted exactly in 97.5–97.7% of sweeps |
| The price then recovers | **Not within a minute** | After 1 minute displacement is 90%, 135% and 103% of the initial move |
| The other side of the book stays put | **Fails** | It follows by 0.6, 1.1 and 4.3 ticks within 1 ms and closes most of the spread within a minute |
| Shape f is constant | **Fails** | Within a day, YDEX depth near the quote ranges from 0.09 to 1.2 of its mean (10th to 90th percentile) |
| Refill starts at the far end of the gap | Mostly | 78–83% of first refills |
| One exponential describes recovery | **Fails** | On SFIN displacement grows after the sweep |
| Model 1 or Model 2 | Cannot tell | The data violate what both models share |

Red is the quote that was hit, blue the opposite quote, in ticks, against the time since the sweep. The spread
closes because blue rises to red, not because red comes back.

![](results/study5/recovery.png)

**Reading.** The paper's book is a reservoir that refills at a fixed mid price. The books we see reprice: after a
sweep, liquidity re-forms around the new price. Over the first minute impact behaves as
permanent. Later the picture is unclear: by 30 minutes SFIN and GEMC have drifted back
(17% and 13% left), YDEX has not (96%), and all three intervals are wide. In the few sweeps with no other trade for
a minute around them, some recovery shows earlier (59% left on SFIN after a minute, 94 events).

[Details, all nine assumptions and intervals](results/study5/README.md) · [Methods](studies/study5_methods.md) ·
[Protocol](studies/study5_protocol.md)

## 6. Does the model forecast cost?

We took runs of at least three same-side trades at most a second apart, as a stand-in for a split order, and
forecast the average price of each run from the book just before it. 34,405 runs on 23 later days (14 April–20 May
2025), none used for fitting.

| Forecast | Mean absolute error, bp |
|---|---:|
| Paper's Model 1, calibrated smooth shape | 0.864 |
| Paper's Model 2, calibrated smooth shape | 0.875 |
| Model 1 recovery on the actual queues | 0.395 |
| Walk the actual queues, no recovery | 0.388 |
| Walk the actual queues + learned correction | **0.371** |

- **The current book matters, the recovery law does not.** Replacing the calibrated shape with the queues actually
  displayed halves the error. Adding recovery on top makes it slightly worse.
- **The learned correction is real but small.** A gradient-boosted model on ten features of the initial book lowers
  the error by 4.5% (0.017 bp). With stocks weighted equally the gain is 8.8% [3.9, 14.8], below the 10% target set
  in advance. It comes from orders that walk more than two ticks into the book (11.1%) and from the thinnest stock.
  On two stocks the model never saw, it is 1.4% [−1.9, 3.4].

[Details](results/study5/execution/README.md) · [Protocol](studies/execution_protocol.md)

---

## How far to trust this

- **Studies 1–3** are computed inside the model and checked against a numerical optimiser. Solid.
- **Study 5** is descriptive and careful: held-out days, intervals resampled by whole day, a placebo, a simulated
  power check, and the nulls are reported. Its limits: ten levels only, no order IDs, one venue, three stocks. The
  events are other people's orders, which are sent when the price is about to move anyway. So "the price does not
  come back" is true of public sweeps; an order of ours may recover more, as the isolated sweeps hint. Volume "refill" numbers are distorted by
  price drift (the placebo fails there) and are not used above.
- **Study 6** does not test a split order. A run's total size is known only afterwards, and runs grow large
  precisely when the book refills. The comparison between forecasts is fair; using the numbers as a pre-trade cost
  estimate for your own order is not. Runs last seconds, so recovery had little chance to matter.
- We could not rerun Studies 5–6 here: the raw MOEX data stay on the machine that holds them. The published tables
  are consistent with the text, and the code's tests pass.

## What is still open

1. **A model where the book reprices.** Both quotes move and liquidity re-forms at the new price. The paper's
   fixed-mid reservoir is the wrong picture; nobody has the optimal schedule for the right one with a general shape.
2. **The same tests on your own parent orders.** Only they separate impact from information and make the cost
   forecast usable.
3. **Is the closed form of Study 2 new?** We could not read the companion paper of Hey, Bouchaud et al. (2023).
   Check before claiming it.

## Run

```
pip install -r requirements.txt
python -m studies.study1_reproduce      # 15 s
python -m studies.study2_power_law      # 5 s
python -m studies.study3_robustness     # 10 s
python -m unittest discover -s tests
```

Study 4 downloads 433 MB from Binance (`python -m afs.data`, then `studies.study4_recovery_mode`). Studies 5–6 need
a local MOEX export linked as `data/moex`; commands are in the [detail](results/study5/README.md)
[pages](results/study5/execution/README.md).

## Layout

```
afs/core.py        the paper: shapes, cost, both theorems, numerical optimiser
afs/book.py        MOEX snapshots: sweeps, matched controls, depth tracking
afs/execution.py   run-cost forecast from the initial book
afs/impact.py      recovery modes driven by public order flow (Study 4)
studies/           one script per study, protocols and methods
results/studyN/    tables and figures
tests/             reductions to the paper's formulas, synthetic-book checks
paper/             the paper
```
