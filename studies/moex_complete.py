"""Post-audit sensitivity on full held-out days, keeping the original forecasts fixed."""

import numpy as np
import pandas as pd
from afs.book import OUT, SYMS, CLOCK, jobs
from studies.moex_stats import load, daily_curves, weights, ratio, estimate, save
from studies.moex_cost import score


def main():
    days = pd.read_csv(OUT / "days.csv")
    fits = pd.read_csv(OUT / "fits.csv")
    shape = pd.read_csv(OUT / "shape.csv")
    scores, curves = [], []
    for sym in SYMS:
        dates = set(days.query("symbol==@sym and full==1 and split=='holdout'").day.astype(str))
        data = [load(j) for j in jobs("holdout") if j[0] == sym and j[1] in dates]
        profile = shape.query("symbol==@sym and split=='train' and side=='both'").density.values
        params = {
            (r.metric, r.model): [r.p0, r.p1, r.p2, r.p3] for r in fits[fits.symbol == sym].itertuples()
        }
        runs = [{k[4:]: v for k, v in z.items() if k.startswith("run_")} for z in data]
        score(sym, runs, profile, params, scores)
        w = weights(len(data))
        daily = np.stack([daily_curves(z)["all"] for z in data])
        for i, t in enumerate(CLOCK):
            row = dict(symbol=sym, days=len(data), seconds=t, n=int(daily[:, 2, i, 0].sum()))
            for k, name in enumerate(["hit", "opposite", "mid", "spread", "D", "E", "moving"]):
                y = ratio(w @ daily[:, 0, i, k], w @ daily[:, 1, i, k])
                row.update(estimate(y, name))
            curves.append(row)
    save(scores, "full_day_cost")
    save(curves, "full_day_curves")


if __name__ == "__main__":
    main()
