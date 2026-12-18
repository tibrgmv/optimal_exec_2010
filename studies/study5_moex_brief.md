# Study 5 brief: test the paper's order-book model on Moscow Exchange order-book data

This is a task description for whoever runs Study 5. It assumes you have this repository and order-book data
from the Moscow Exchange (MOEX), and nothing else from the conversations that produced Studies 1–4.

## Goal

Find out whether the limit-order-book model of Alfonsi, Fruth & Schied (2010, [paper](../paper/0708.1756v3.pdf))
describes how a real book reacts to and recovers from large market orders, and which of its two recovery modes
is closer to the data. "Done" is a table of the paper's assumptions, each marked holds / fails / cannot tell, with
the measurement and its uncertainty behind every mark. A clear "fails" is a valid result. A result you cannot
defend against the checks in the section "What makes a result believable" is not.

## The model in one paragraph

Above the best ask the book holds f(x) shares per unit of price at distance x. A buy market order of size E eats
the book up to distance D, where F(D) = ∫₀ᴰ f = E. So E is the volume missing from the ask side and D is the
displacement of the best ask. The bid side is not affected by a buy. Afterwards the book refills:

- **Model 1:** the missing volume decays, E(t) = E₀·e^(−ρt), and D(t) = F⁻¹(E(t)).
- **Model 2:** the displacement decays, D(t) = D₀·e^(−ρt), and E(t) = F(D(t)).

Further assumptions: the shape f is constant in time; recovery is complete (no permanent impact); the refill
restores the full density f from the far end of the gap inward, so the best ask walks back; the "unaffected"
price is a martingale that the large trader does not move. Sell orders mirror all of this on the bid side.

Two facts from Studies 2–3 that shape the test:

- If F is a power law, F(D) ∝ D^(k+1), the two models are identical: E decaying at rate ρ is D decaying at rate
  ρ/(k+1). **The modes can only be told apart where the elasticity of F, d ln F / d ln D, changes with depth.**
  Measure that elasticity first. If it is constant over the depths that orders actually reach, report "the modes
  coincide here" with the rate, and do not force a winner.
- The optimal schedule barely depends on the model (≤ 0.2% of cost), but the predicted cost depends on it
  strongly. So the quantity worth validating is predicted cost and recovery speed, not the shape of the schedule.

## Why Study 4 does not answer the question

Study 4 used Binance 1-second candles: last price and taker buy/sell volume. Do not build on its conclusions.

1. No book was observed. Neither E, D, f nor any refill was measured; a response function was fitted to
   aggregate flow and called a "shape".
2. The public flow is endogenous: it is autocorrelated and reacts to price. A fit of price on flow mixes impact
   with the flow's own predictability.
3. The response was close to a power law, where the two modes are the same model. The comparison had almost no
   power, so "no difference" meant "cannot tell".
4. Price was the last trade, not the mid-quote, so trade sign and price are tied mechanically inside a bar.
   Part of the R² and part of the measured concavity come from that.
5. The order of trades inside 10 seconds was lost.
6. The fitted half-life grew with the measurement horizon. That is expected from point 2 as well as from
   multi-scale recovery, so it does not measure recovery.
7. Two months, three liquid coins, one market regime; ETH was unstable out of sample at long horizons.
8. No test on simulated data showed that the method can recover a known truth.

## Step 0. Know the data before measuring anything

Write down, in the report: which instruments and dates; whether the data are a full order log (every add,
cancel, modify, trade, with order ids) or snapshots (how many levels, how often); timestamp resolution; whether
the aggressor side and the aggressor's order id are given; how hidden (iceberg) volume appears; lot and tick
sizes; the trading schedule (opening and closing auctions, main and evening sessions, clearing breaks on the
derivatives market).

Then:

- Rebuild the book and prove it is right: it never crosses; every trade happens at the prevailing best quote;
  traded volume matches the reduction of resting volume (the mismatch is hidden liquidity, report its share);
  if snapshots exist, the rebuilt book equals them.
- Keep continuous trading only. Drop auctions, the first and last 5–10 minutes of each session, clearing breaks
  and trading halts.
- Take at least three instruments that differ in liquidity and in tick size relative to spread (for example one
  where the spread is usually one tick and one where it is many), and at least 60 trading days. Hold out the
  last third of the days and do not look at it until the method is fixed.

## Step 1. The shape f, and whether it is a "shape" at all

- Average density of resting volume by distance from the best quote, per side, in ticks and in units of the
  average spread. Is it decreasing (the paper's convenient case), hump-shaped, or with gaps?
- How constant is it? Compare the instantaneous book just before each event with the average: the ratio of
  available volume within k ticks, its distribution, its intraday pattern and day-to-day drift.
- Elasticity d ln F / d ln D as a function of depth. This decides whether Step 3 can separate the modes.
- Sanity check of the mechanics: the displacement D₀ caused by an aggressive order should equal F⁻¹(E₀) computed
  from the book one event before. Deviations measure hidden liquidity and book-keeping errors.

## Step 2. Events

An event is one aggressive order (all its fills together, by aggressor id or by identical timestamp and side)
that removes at least one full price level. Record: time, side, E₀, D₀ in ticks, the number of levels swept,
the spread and the depth profile just before, and the 1-minute volatility before.

- Bucket events by E₀ relative to the depth at the best quote and by D₀ in ticks. Report the count per bucket;
  a bucket with fewer than about 200 events is not used for conclusions.
- Mark an event "isolated" if no other aggressive order above a small threshold arrives on either side within
  the measurement window. Analyse isolated events and all events separately; isolated ones are cleaner but
  selected.
- For every event draw matched control moments: same instrument, same time of day (± 15 min), similar spread and
  depth, no event. Every curve below is reported as event minus control. Without this, ordinary book dynamics
  and drift are mistaken for recovery.

## Step 3. Recovery, measured directly

For each event track, from 1 ms (or the best resolution) to 30 minutes on a log time grid, in clock time and in
event time:

- **D_ask(t):** best ask minus best ask just before the event (for a buy; mirror for a sell).
- **D_bid(t):** best bid minus best bid just before. The model says it stays at zero.
- **Spread(t)** and **mid(t)** relative to before. Mid shift that never returns is permanent impact, which the
  model does not have; excess spread is the paper's D if the bid really stays.
- **E(t):** volume missing on the hit side inside the price band that the order emptied, relative to the volume
  there just before the event. Compute it for a band fixed in price and for a band that moves with the opposite
  best quote, and report whether the conclusions depend on the choice.
- **Refill flow:** new limit orders minus cancellations per unit time, by price level inside and beyond the gap.

Questions, each with an estimate and a confidence interval:

1. **Does the book recover at all?** Share of D₀ and of E₀ recovered at 1 s, 10 s, 1 min, 10 min, 30 min, by
   size bucket. The share that never returns is the permanent part.
2. **Is recovery exponential?** Fit one exponential, two exponentials and a power law to the average curves.
   Compare them on the held-out days. Report the half-lives.
3. **Which variable decays at a size-independent rate?** Model 1: E(t)/E₀ is the same curve for all sizes.
   Model 2: D(t)/D₀ is. Plot both families of curves by size bucket and test the collapse (for example the
   spread of the time to recover one half, across buckets, with bootstrap intervals). Do this only on depths
   where Step 1 showed a varying elasticity; elsewhere both collapse or neither.
4. **What drives the refill rate?** Model 1 implies a refill flow proportional to E; Model 2 implies one
   proportional to D·f(D). Regress the measured refill flow in short intervals on both state variables, with
   instrument and time-of-day effects. This uses every moment of every recovery and does not need clean decay
   curves, so it is the sharpest test of the two modes.
5. **Where does the refill land?** The model refills from the far end of the gap inward at full density. Check
   whether new orders arrive inside the gap near the current best, at the old best price, or everywhere at once
   at partial density.
6. **Does the other side stay put?** Size and timing of the bid's move after a buy, and the reverse.
7. **Does the state before the event matter?** The same E₀ into a thin and into a thick book: the model says
   only D₀ = F⁻¹(E₀) matters.

## Step 4. Does the model predict cost?

Nobody's own orders are in the data, so this step is indirect; say so in the report.

- Calibrate on the training days: f from Step 1; ρ and the mode from Step 3; for comparison the block-book model
  of Obizhaeva–Wang (constant f) and a model with a permanent part and two recovery rates if Step 3 supports
  them.
- Find runs of same-side aggressive orders close in time as stand-ins for split orders. For each run predict the
  execution price of every order from the model state left by the earlier ones, and compare with the realised
  price relative to the mid before the run. Score each model by the error of predicted run cost on the held-out
  days, in basis points and relative to a no-model benchmark (half spread plus walking the book as it stood).
- With the calibrated parameters and their bootstrap spread, use `afs.optimal`, `afs.block` and `afs.cost` to
  compute the model's own cost of the optimal schedule, of rule (27) and of equal slices for a few realistic
  order sizes and horizons. State whether the differences between schedules exceed the parameter uncertainty.
- Do not replay a hypothetical order through the historical book and report its cost as a result. The historical
  book does not react to that order, so the number is only a lower bound.

## What makes a result believable

1. **Simulation first.** Build a simulator of a book that follows Model 1 exactly and one that follows Model 2,
   with the measured f, realistic noise in the price, and random extra orders. Run the whole pipeline of Steps
   2–3 on both. It must name the right model, and it must say "cannot tell" when f is a pure power law. Report
   the smallest elasticity variation and event count at which it can tell. No real-data conclusion about the
   modes is allowed below that threshold.
2. **Held-out days** for every fitted number and every model comparison; fixed before looking.
3. **Uncertainty by resampling whole days**, not events; events within a day are dependent.
4. **Placebo.** Shift every event by a random few minutes and rerun: all effects must vanish.
5. **Robustness.** Repeat with the event threshold, the isolation window and the control-matching rule each
   changed once. A conclusion that flips is reported as fragile.
6. **Every instrument separately**, then together. Do not pool before checking that they agree.
7. **Selection.** Sweeps happen more often when the book is thin or when news arrives. Compare events followed
   by continuation with the rest, and say how much of the "permanent" part controls remove.
8. **Report nulls and failures** in the same table as the successes, with sample sizes.

## Deliverables

Follow the layout of this repository:

- `afs/book.py` (book reconstruction, event extraction), `studies/study5_moex.py` with one command per step,
  `tests/` with the reconstruction invariants and the simulation check of point 1.
- `results/study5/`: tables as csv and figures as png. Aggregates only; raw MOEX data stay on the machine that
  holds them and do not enter the repository.
- A section "5. Does the book behave as the paper says? MOEX" in the [README](../README.md), in the style of the
  other sections, built around the assumptions table:

| Assumption of the paper | Verdict | Measurement |
|---|---|---|
| Impact of one order is F⁻¹(E₀) from the standing book | | |
| Shape f is constant in time | | |
| The opposite side does not move | | |
| Recovery is complete (no permanent impact) | | |
| Recovery is exponential with one rate | | |
| The rate does not depend on order size | | |
| Model 1 (volume decays) or Model 2 (displacement decays) | | |
| Refill restores the gap from the far end at full density | | |
| The calibrated model predicts the cost of order runs out of sample | | |

- Update "Where a real contribution is left" and "Limits" in the README according to what was found, and
  replace the Study 4 section by two sentences that point to Study 5 if Study 5 supersedes it.
