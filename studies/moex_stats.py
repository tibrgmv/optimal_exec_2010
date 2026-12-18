"""Day-cluster statistics. All ratios use the same pairs in numerator and denominator."""

from functools import lru_cache
import numpy as np
import pandas as pd
from scipy.optimize import least_squares, brentq
from afs.book import CACHE, OUT, SYMS, CLOCK, UPDATES, FLOW_T, jobs

NBOOT = 999
HORIZON = np.r_[CLOCK, UPDATES]
SCALE = ["seconds"] * len(CLOCK) + ["updates"] * len(UPDATES)
AGG = ["hit", "opposite", "mid", "spread", "D", "E", "moving", "E_per_print", "raw_mid", "raw_hit"]
SIZES = ["q1", "q2", "q3"]


def save(rows, name):
    out = pd.DataFrame(rows)
    out.to_csv(OUT / (name + ".csv"), index=False, float_format="%.8g")
    return out


def load(job):
    with np.load(CACHE / f"{job[0]}{job[1]}.v3.npz") as z:
        return {k: z[k] for k in z}


@lru_cache(None)
def weights(n):
    rng = np.random.default_rng(501)
    return np.vstack([np.ones(n), rng.multinomial(n, np.full(n, 1 / n), size=NBOOT)])


def ci(arr):
    # Some isolation windows have no observations at all.
    import warnings

    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="All-NaN slice encountered")
        return np.nanpercentile(arr[1:], [2.5, 97.5], axis=0)


def ratio(num, den):
    return np.divide(num, den, out=np.full_like(num, np.nan, dtype=float), where=den != 0)


def estimate(x, label="estimate"):
    lo, hi = ci(x)
    return {label: x[0], label + "_lo": lo, label + "_hi": hi}


def elasticity(f):
    return np.diff(np.log(np.cumsum(f, axis=-1)), axis=-1) / np.diff(np.log(np.arange(1, 11)))


def group_masks(z):
    rel = z["q"] / z["best"]
    d = z["d"]
    yield "all", np.ones(len(d), bool), "adj"
    for name, mask in zip(SIZES, [rel < 1.5, (rel >= 1.5) & (rel < 3), rel >= 3]):
        yield name, mask, "adj"
    for name, mask in [
        ("d1", d == 1),
        ("d2", d == 2),
        ("d3_4", (d >= 3) & (d <= 4)),
        ("d5+", d >= 5),
        ("isolated1", z["quiet"] > 1),
        ("isolated5", z["quiet"] > 5),
        ("multilevel", z["levels"] >= 2),
        ("continuation", z["continuation"]),
        ("other", ~z["continuation"]),
        ("buy", z["side"] == 1),
        ("sell", z["side"] == -1),
    ]:
        yield name, mask, "adj"
    for label, horizon in [
        ("isolated10", 10),
        ("isolated60", 60),
        ("isolated600", 600),
        ("isolated1800", 1800),
    ]:
        yield label, z["quiet"] > horizon, "adj"
    for name in ("placebo", "tight"):
        yield name, np.ones(len(d), bool), name


def daily_curves(z):
    sums = {}
    for group, mask, source in group_masks(z):
        a = z[source][mask]
        raw = z["raw"][mask]
        hit, opp, e, moving = a.transpose(2, 0, 1)
        mid = (hit + opp) / 2
        valid = np.isfinite(hit)
        if source == "placebo":
            raw = np.full_like(raw, np.nan)
        y = np.stack(
            [
                hit,
                opp,
                mid,
                hit - opp,
                hit,
                e,
                moving,
                e,
                np.where(valid, raw[:, :, :2].mean(2), np.nan),
                np.where(valid, raw[:, :, 0], np.nan),
            ],
            axis=2,
        )
        den = np.isfinite(y).astype(float)
        for k, key in [(4, "d"), (5, "gap"), (6, "gap"), (7, "q")]:
            den[:, :, k] *= z[key][mask, None]
        sums[group] = np.stack([np.nansum(y, axis=0), den.sum(0), np.isfinite(y).sum(0)])
    return sums


def curves(sym, split, days, records):
    samples = {}
    for group in days[0]:
        x = np.stack([d[group] for d in days])
        w = weights(len(x))
        b = (w @ x[:, :2].reshape(len(x), -1)).reshape(len(w), 2, len(HORIZON), -1)
        y = ratio(b[:, 0], b[:, 1])
        if group in ["all", *SIZES]:
            samples[group] = y[:, : len(CLOCK), :]
        n = x[:, 2].sum(0)
        if group == "placebo":
            y = y[:, :, :8]
        with np.errstate(invalid="ignore"):
            lo, hi = ci(y)
        for i, (scale, h) in enumerate(zip(SCALE, HORIZON)):
            row = dict(
                symbol=sym,
                split=split,
                group=group,
                scale=scale,
                horizon=h,
                n=int(n[i, 0]),
                n_E=int(n[i, 5]),
                n_moving=int(n[i, 6]),
            )
            for k, metric in enumerate(AGG[: y.shape[-1]]):
                row.update({metric: y[0, i, k], metric + "_lo": lo[i, k], metric + "_hi": hi[i, k]})
            for k, key in [(4, "D"), (5, "E"), (6, "moving")]:
                row.update(
                    {
                        key + "_recovered": 1 - y[0, i, k],
                        key + "_rec_lo": 1 - hi[i, k],
                        key + "_rec_hi": 1 - lo[i, k],
                    }
                )
            records.append(row)
    return samples


def shape_day(z, day, split, sym):
    a = {k[6:]: v.item() for k, v in z.items() if k.startswith("audit_")}
    control = z["control"]
    distance = np.abs(z["time"][control >= 0] - control[control >= 0])
    a.update(
        median_control_lag_s=np.median(distance),
        min_control_lag_s=distance.min(),
        max_control_lag_s=distance.max(),
        day=day,
        symbol=sym,
        split=split,
        full=int(a["first"] < 36660 and a["last"] > 66540),
    )
    return a


def audit_table(days):
    out = []
    for (sym, split), d in days.groupby(["symbol", "split"]):
        w = weights(len(d))
        row = dict(symbol=sym, split=split, days=len(d), full=d.full.sum())
        for col in [
            "rows",
            "crossed",
            "invalid",
            "ties",
            "gaps",
            "orders",
            "events",
            "matched",
            "verified",
            "ambiguous",
            "beyond",
            "quoted_sweeps",
            "volume",
            "unexplained",
            "displaced",
        ]:
            row[col] = d[col].sum()
        for col in ["spread", "one_tick", "median_update_ms", "noise", "mid"]:
            row.update(estimate(w @ d[col].values / len(d), col))
        for key, x, y in [
            ("walk", "sweep_correct", "quoted_sweeps"),
            ("impact", "correct", "verified"),
            ("at_best", "best_hits", "orders"),
            ("within_tick", "vwap_ok", "price_checked"),
            ("residual", "unexplained", "volume"),
        ]:
            row.update(estimate((w @ d[x].values) / (w @ d[y].values), key))
        out.append(row)
    return save(out, "audit")


def shape_table(sym, split, profiles, spread, records):
    w = weights(len(profiles))
    for side, f in zip(["ask", "bid", "both"], [profiles[:, 0], profiles[:, 1], profiles.mean(1)]):
        boot = w @ f / len(f)
        elasticity_curve = elasticity(boot)
        for i in range(10):
            row = dict(
                symbol=sym,
                split=split,
                side=side,
                tick=i,
                spreads=i / spread,
                daily_sd=f[:, i].std(ddof=1),
                **estimate(boot[:, i], "density"),
                **estimate(boot[:, i] * spread, "per_spread"),
            )
            if i:
                row.update(estimate(elasticity_curve[:, i - 1], "elasticity"))
            records.append(row)
    return boot


def within(x, y, keys):
    """Sufficient cross-products after absorbing fixed effects by stratum."""
    if len(x) == 0:
        return np.zeros((x.shape[1] + 1,) * 2)
    a = np.column_stack((x, y))
    _, k = np.unique(keys, return_inverse=True)
    count = np.bincount(k)
    mean = np.array([np.bincount(k, weights=v) / count for v in a.T]).T
    r = a - mean[k]
    return r.T @ r


def flow_day(z, f):
    """Regress incremental net flow on the state at the left endpoint of each interval."""
    x = []
    for k, t in enumerate(FLOW_T):
        dt = t - (FLOW_T[k - 1] if k else 0)
        if k:
            early = z["raw"][:, np.flatnonzero(CLOCK == FLOW_T[k - 1])[0]]
            d, e = early[:, 0], early[:, 2]
        else:
            d, e = z["d"], z["gap"]
        df = d * f[np.clip(np.nan_to_num(d).astype(int) - 1, 0, 9)]
        rate = z["net"][:, k, 0] / dt
        ok = (d >= 0) & (d <= 10) & np.isfinite(rate + df + e)
        x.append(within(np.column_stack((e[ok], df[ok])), rate[ok], z["time"][ok] // 1800))
    return np.stack(x)


def regression(sym, train, test, records):
    for k, t in enumerate(FLOW_T):
        a, b = train[:, k], test[:, k]

        def boot(m):
            return np.einsum("ij,jkl->ikl", weights(len(m)), m)

        def risk(m, beta):
            vec = np.column_stack((beta, -np.ones(len(beta))))
            return np.einsum("bi,bij,bj->b", vec, m, vec)

        tr, te = boot(a), boot(b)
        for name, keep in [("E", [0]), ("Df", [1]), ("joint", [0, 1])]:
            mat = tr[:, keep][:, :, keep]
            coef = np.zeros((len(tr), 2))
            coef[:, keep] = (np.linalg.pinv(mat) @ tr[:, keep, -1, None])[:, :, 0]
            r2 = 1 - risk(te, coef) / te[:, -1, -1]
            records.append(
                dict(
                    symbol=sym,
                    end_s=t,
                    model=name,
                    **estimate(coef[:, 0], "E"),
                    **estimate(coef[:, 1], "Df"),
                    **estimate(r2, "test_r2"),
                )
            )


def features(sym, day, split, z, f):
    depth = z["depth5"] / f[:5].sum()
    delta = z["adj"][:, 6, 0]
    thin = (depth < 1).astype(float)
    ok = np.isfinite(delta)
    # Condition on exact executed size and initial displacement within date and symbol.
    c = within(thin[ok, None], delta[ok], z["q"][ok].astype(np.int64) * 100000 + z["d"][ok])
    flow = z["flow"]
    positive = flow[:, :, 5] >= 0
    anyfill = positive.any(1) & (z["d"] >= 3)
    first = flow[np.arange(len(flow)), positive.argmax(1)]
    single = anyfill & (first[:, 7] == 1)
    row = dict(
        symbol=sym,
        day=day,
        split=split,
        n=len(depth),
        p10=np.quantile(depth, 0.1),
        median=np.median(depth),
        p90=np.quantile(depth, 0.9),
        mean=depth.mean(),
        before13=np.mean(depth[z["time"] < 13 * 3600]) if (z["time"] < 13 * 3600).any() else np.nan,
        after16=np.mean(depth[z["time"] >= 16 * 3600]) if (z["time"] >= 16 * 3600).any() else np.nan,
        thin_num=c[0, 1],
        thin_den=c[0, 0],
        first=anyfill.sum(),
        single=single.sum(),
        old=(single & (first[:, 5] == 0)).sum(),
        far=(single & (first[:, 5] == 2)).sum(),
        partial=(single & (first[:, 5] == 0) & (first[:, 6] < z["best"])).sum(),
    )
    return row


def summary_features(frame):
    rows = []
    for (sym, split), d in frame.groupby(["symbol", "split"]):
        w = weights(len(d))
        row = dict(symbol=sym, split=split, n=d.n.sum(), first=d["first"].sum(), single=d.single.sum())
        for col in ["p10", "median", "p90", "mean", "before13", "after16"]:
            x = d[col].values
            row.update(estimate(ratio(w @ np.nan_to_num(x), w @ np.isfinite(x)), col))
        for x, y, key in [
            ("thin_num", "thin_den", "thin_effect"),
            ("old", "single", "at_old"),
            ("far", "single", "at_far"),
            ("partial", "old", "partial_old"),
        ]:
            row.update(estimate(ratio(w @ d[x].values, w @ d[y].values), key))
        rows.append(row)
    return save(rows, "depth_refill")


def model_curve(name, p, t):
    if name == "exp":
        return np.exp(-t / p[0])
    if name == "power":
        return (1 + t / p[0]) ** (-p[1])
    y = p[2] * np.exp(-t / p[0]) + (1 - p[2]) * np.exp(-t / p[1])
    return y if name == "double" else p[3] + (1 - p[3]) * y


def fit(y, name):
    n = {"exp": 1, "power": 2, "double": 3, "floor": 4}[name]
    start = [1.0, 0.5] if name == "power" else [0.1, 20.0, 0.5, 0.1]
    lo = [1e-5, 1e-4, 0.0, 0.0]
    hi = [1e5, 10.0 if name == "power" else 1e5, 1.0, 0.99]
    ok = np.isfinite(y)
    p = least_squares(
        lambda p: model_curve(name, p, CLOCK[ok]) - y[ok], start[:n], bounds=(lo[:n], hi[:n]), max_nfev=300
    ).x
    if n >= 3 and p[0] > p[1]:
        p[0], p[1], p[2] = p[1], p[0], 1 - p[2]
    return p


def half(name, p):
    if model_curve(name, p, 1e6) > 0.5:
        return np.inf
    return brentq(lambda t: model_curve(name, p, t) - 0.5, 0, 1e6)


def fitting(sym, train, test, records):
    params = {}
    for key in ["D", "E", "moving"]:
        k = AGG.index(key)
        y, ytest = train["all"][:, :, k], test["all"][:, :, k]
        errors = {}
        for name in ["exp", "double", "power", "floor"]:
            p = fit(y[0], name)
            params[key, name] = p
            pred = model_curve(name, p, CLOCK)
            errors[name] = np.sqrt(np.nanmean((ytest - pred) ** 2, axis=1))
            half_lives = np.array([half(name, fit(r, name)) for r in y[1:101]])
            low, high = np.percentile(half_lives, [2.5, 97.5], method="nearest")
            records.append(
                dict(
                    symbol=sym,
                    metric=key,
                    model=name,
                    half_s=half(name, p),
                    half_lo=low,
                    half_hi=high,
                    **{f"p{i}": v for i, v in enumerate(p)},
                    **estimate(errors[name], "test_rmse"),
                    **estimate(errors[name] - errors["exp"], "vs_exp"),
                )
            )
    return params
