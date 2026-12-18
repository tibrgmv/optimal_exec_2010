# Optimal execution in a limit order book: replication and a test on real books

Alfonsi, Fruth & Schied (2010), *Optimal execution strategies in limit order books with general shape functions*,
Quantitative Finance 10(2) ([arXiv 0708.1756](paper/0708.1756v3.pdf)).

**The paper.** Buy $X_0$ shares by time $T$ in $N+1$ market orders. Each order eats into a book of arbitrary shape
$f(x)$ and pushes the price up; between orders the book recovers at rate $\rho$. Either the eaten volume decays (Model 1) or
the price displacement does (Model 2). The optimum is a block, equal trades, a block.

## The result

1. **The paper is correct.** Its theorems match a numerical optimiser. Two details of its text are not.
2. **Its schedule barely matters; its cost forecast does.** A rule that ignores the book's shape loses at most
   0.2% of cost. The forecast of that cost changes 12× with the shape and 2.5× with the model.
3. **On real books the forecast is where the model fails.** On Moscow Exchange the price does not recover in the
   first minute after a large order, and the book's shape is not constant. Reading the cost off the book in front
   of you has half the error of the calibrated model, or less.

In short: the paper's model answers the easy question (how to split) and not the one that matters (what it will
cost). For that, the current book is a better guide than the model.

---

## 1. Does the paper reproduce?

Setting of the paper's Figure 4: $X_0 = 100{,}000$, $q = 5{,}000$, $\rho = 20$, $T = 1$, $N = 10$, shapes $f(x) = q/(1+|x|)^{\alpha}$.

- Theorems 4.1 and 5.1 match a search over all strategies to 0.001 share, for five shapes in both models.
- Proposition 6.2 (permanent impact) reproduces only if the state $D$ is the decaying part of the impact, not $D$ as
  defined in the paper's equation (28).
- Example 5.5: neither strategy named in the paper is optimal. They cost 14.08 and 9.33; the optimum costs 8.29.

![](results/study1/figure4.png)

## 2. Power-law books in closed form

Take a book where an order of size $E$ moves the price by $c\,E^{\delta}$. With $\delta = 1$ this is the block
book, with $\delta = 1/2$ the square-root law.

**Models 1 and 2 are the same model.** If volume decays at rate $\rho$, displacement decays at rate $\delta\rho$.

**The optimum has a formula.** Let $\tau = T/N$ be the time between trades and

$$a = e^{-\rho\tau}, \qquad K = \left(\frac{1 - a^{1+\delta}}{1 - a}\right)^{1/\delta}.$$

| Trade | Size |
|---|---|
| First | $\xi_0 = \dfrac{X_0}{N(1-a) + K}$ |
| Each of the middle ones | $(1-a)\,\xi_0$ |
| Last | $(K-a)\,\xi_0$ |

**So does the cost.** Trading continuously,

$$\text{cost} = \frac{c\,X_0^{1+\delta}}{\left(\rho T + (1+\delta)^{1/\delta}\right)^{\delta}}.$$

Under the square-root law the cost falls as $(\rho T)^{-1/2}$, not $(\rho T)^{-1}$: splitting an order helps much
less than in the block book.

We have not confirmed that this formula is new (see Limits).

![](results/study2/power_law.png)

## 3. What a wrong model costs

| Trade this instead of the optimum | Extra cost |
|---|---|
| Block-book rule, which needs no shape at all | 0.00–0.19% |
| The other model's optimum | 0.00–0.15% (11% in one corner case) |
| Optimum for $\rho$ twice too large / too small | up to 0.6% / up to 5% |
| $N+1$ equal trades | 0.00–0.8% |

The same order is forecast to cost 0.57 to 6.7 per share depending on shape and model.

![](results/study3/robustness.png)

## 4. Does a real book behave as the paper says?

Ten-level order-book snapshots for three Moscow Exchange stocks (YDEX, SFIN, GEMC), 60 days, January–April 2025.
The method was fixed on the first 40 days; the numbers are from the last 20. We look at 124,254 market orders
that removed at least one price level, each compared with a quiet moment of the same day.

| Assumption of the paper | Verdict | Evidence |
|---|---|---|
| Immediate impact is read off the standing book | **Holds** | New best quote predicted exactly in 97.5–97.7% of cases |
| The price then recovers | **Not within a minute** | After 1 minute the displacement is 90%, 135% and 103% of the initial move |
| The other side of the book stays put | **Fails** | It follows within 1 ms and closes most of the spread within a minute |
| Shape $f$ is constant | **Fails** | Within a day, YDEX depth near the quote ranges from 0.09 to 1.2 of its mean |
| Model 1 or Model 2 | Cannot tell | The data violate what both models share |

Red is the quote that was hit, blue the opposite quote. The spread closes because blue rises to red, not because
red comes back.

![](results/study4/recovery.png)

**Cost forecast.** For 55,223 runs of same-side trades on the test days, mean absolute error of the forecast
average price, in basis points:

| | Walk the book as displayed | Model 1, calibrated | Model 2, calibrated |
|---|---:|---:|---:|
| YDEX | **0.38** | 0.72 | 0.73 |
| SFIN | **0.87** | 1.68 | 1.70 |
| GEMC | **2.42** | 11.79 | 13.03 |

[Methods and protocol](studies/moex_methods.md) · [All tables](results/study4/)

## Limits

- Sections 1–3 are computed inside the model.
- Section 4 observes other people's orders, which are often sent just before the price moves anyway. An order of
  your own may recover more. Ten levels, no order IDs, one venue, three stocks.
- The runs in the cost table are a stand-in for a split order, last seconds, and their size is known only
  afterwards. The table compares forecasts fairly; it is not a cost estimate for your own order.
- The raw exchange data are not in the repository, so Section 4 cannot be rerun from here.
- The closed form of Section 2 may already be in the companion paper of Hey, Bouchaud et al. (2023), which we
  could not access.

## Run

```
pip install -r requirements.txt
python -m studies.study1_reproduce
python -m studies.study2_power_law
python -m studies.study3_robustness
python -m unittest discover -s tests

# Section 4 needs a local MOEX export linked as data/moex
python -m studies.study4_moex prepare --split train
python -m studies.study4_moex prepare --split holdout
python -m studies.study4_moex step4
```

## Layout

```
afs/core.py       the paper: shapes, cost, both theorems, numerical optimiser
afs/book.py       order-book snapshots: large orders, matched controls, depth
studies/          one script per section; moex_* are parts of Section 4
results/studyN/   tables and figures
tests/            checks against the paper's formulas and on synthetic books
paper/            the paper
```
