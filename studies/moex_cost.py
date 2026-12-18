"""Indirect out-of-sample test on observed runs. No counterfactual trade replay."""

import numpy as np
from afs import power, cost, optimal, block
from studies.moex_stats import weights, estimate, fit, AGG


def shape_params(f):
    # Regress mean displayed density (tick centres) on the paper's shifted power shape.
    slope, intercept = np.polyfit(np.log(np.arange(10) + 1.5), np.log(f), 1)
    return np.exp(intercept), np.clip(-slope, -0.95, 0.95)


def predict(z, shape, params, model):
    """Vectorise over live runs. Each forecast uses only earlier fills, current size and lag."""
    count = z["count"]
    start = np.cumsum(count) - count
    vol = np.add.reduceat(z["qty"], start)
    paid = np.add.reduceat(z["paid"] * z["qty"], start) / vol
    if model == "static":
        return (z["static"] - paid) * 1e4 / z["mid"], paid * 1e4 / z["mid"]
    S = shape
    state = np.zeros(len(count))
    total = np.zeros(len(count))
    slow = np.zeros_like(state)
    fixed = np.zeros_like(state)
    for k in range(count.max()):
        live = np.flatnonzero(count > k)
        i = start[live] + k
        dt = z["dt"][i]
        q = z["qty"][i]
        if model == "two+floor":
            fast_t, slow_t, share, floor = params["D", "floor"]
            state[live] *= np.exp(-dt / fast_t)
            slow[live] *= np.exp(-dt / slow_t)
            d = state[live] + slow[live] + fixed[live]
        elif model == "M1":
            d = S.Finv(state[live] * np.exp(-dt / params["E", "exp"][0]))
        else:
            d = state[live] * np.exp(-dt / params["D", "exp"][0])
        end = S.Finv(S.F(d) + q)
        total[live] += S.Ft(end) - S.Ft(d)
        if model == "two+floor":
            impact = end - d
            state[live] += impact * share * (1 - floor)
            slow[live] += impact * (1 - share) * (1 - floor)
            fixed[live] += impact * floor
        else:
            state[live] = S.F(end) if model == "M1" else end
    return (z["half"] + total / vol - paid) * 1e4 / z["mid"], paid * 1e4 / z["mid"]


def score(sym, days, profile, params, records):
    shapes = {"static": None, "OW": power(profile[0], 0)}
    shapes.update(dict.fromkeys(["M1", "M2", "two+floor"], power(*shape_params(profile))))
    w = weights(len(days))
    for model, S in shapes.items():
        stats = []
        restricted = []
        for z in days:
            if len(z["count"]):
                err, paid = predict(z, S, params, model)
                stats.append([len(err), abs(err).sum(), err @ err, err.sum(), paid.sum()])
                qty = np.add.reduceat(z["qty"], np.cumsum(z["count"]) - z["count"])
                keep = qty <= profile.sum()
                restricted.append([keep.sum(), abs(err[keep]).sum()])
            else:
                stats.append([0] * 5)
                restricted.append([0, 0])
        n, mae, mse, bias, realised = (w @ np.array(stats)).T
        mae = mae / n
        nr, sr = (w @ np.array(restricted)).T
        if model == "static":
            baseline = mae
            baseline_r = sr / nr
        records.append(
            dict(
                symbol=sym,
                model=model,
                runs=int(n[0]),
                within_ten=int(nr[0]),
                **estimate(sr / nr, "limited_mae_bp"),
                **estimate(sr / nr - baseline_r, "limited_vs_static_bp"),
                candidates=sum(int(z["candidates"]) for z in days),
                **estimate(realised / n, "realised_bp"),
                **estimate(mae, "mae_bp"),
                **estimate(np.sqrt(mse / n), "rmse_bp"),
                **estimate(bias / n, "bias_bp"),
                **estimate(mae - baseline, "vs_static_bp")
            )
        )


def schedules(sym, profiles, curves, mid, records):
    """Scenario costs in bp per lot. Use the same resampled dates for shape, rate and price."""
    n = 101
    w = weights(len(mid))[:n]
    prices = w @ mid / len(mid)
    params = [shape_params(x) for x in profiles[:n]]
    for mode, key in [(1, "E"), (2, "D")]:
        taus = [fit(y, "exp")[0] for y in curves["all"][:n, :, AGG.index(key)]]
        for qty in [100, 500]:
            for horizon in [10, 300]:
                values = []
                for (q, alpha), tau, price in zip(params, taus, prices):
                    S = power(q, alpha)
                    a = np.exp(-horizon / (10 * tau))
                    choices = [optimal(S, qty, 10, a, mode), block(qty, 10, a), np.full(11, qty / 11)]
                    values.append([cost(x, S, a, mode) * 1e4 / (price * qty) for x in choices])
                opt, rule, equal = np.array(values).T
                records.append(
                    dict(
                        symbol=sym,
                        mode=mode,
                        qty=qty,
                        horizon_s=horizon,
                        **estimate(opt, "optimal_bp"),
                        **estimate(rule, "rule27_bp"),
                        **estimate(equal, "equal_bp"),
                        **estimate(rule - opt, "rule_gap_bp"),
                        **estimate(equal - opt, "equal_gap_bp")
                    )
                )
