"""One forward test of the correction to the instantaneous book walk."""

import argparse
from multiprocessing import Pool
import numpy as np
import pandas as pd

from afs.book import ROOT, OUT, convert
from afs.execution import CORE, TRANSFER, FEATURE_CACHE, build

DEST = OUT / "execution"
CALENDAR = ROOT / "studies/execution_days.csv"
B = 4999
SEED = 91027


def jobs(split):
    d = pd.read_csv(CALENDAR, dtype=str)
    dates = d.loc[d.split == split, "date"]
    stocks = CORE + TRANSFER if split == "test" else CORE
    return [(s, t) for t in dates for s in stocks]


def prepare_one(job):
    convert(job)
    return build(job)


def prepare(split, workers):
    with Pool(workers) as pool:
        rows = pool.map(prepare_one, jobs(split), chunksize=1)
    pd.DataFrame(rows).to_csv(DEST / f"coverage_{split}.csv", index=False)


def load(split):
    files = [FEATURE_CACHE / f"{s}{t}.feather" for s, t in jobs(split)]
    frame = pd.concat([pd.read_feather(p) for p in files], ignore_index=True)
    assert set(frame.date.unique()) <= {d for _, d in jobs(split)}
    return frame


def draws(n, block=1):
    """Synchronized calendar-day resampling, including days with no eligible run."""
    rng = np.random.default_rng(SEED)
    starts = rng.integers(0, n, (B, (n + block - 1) // block))
    idx = ((starts[:, :, None] + np.arange(block)) % n).reshape(B, -1)[:, :n]
    return np.vstack([np.ones(n), np.eye(n)[idx].sum(1)])


def interval(values, key):
    lo, hi = np.nanpercentile(values[1:], [2.5, 97.5])
    return {key: values[0], key + "_lo": lo, key + "_hi": hi}


def safe_ratio(num, den):
    return np.divide(num, den, out=np.full_like(num, np.nan, dtype=float), where=den > 0)


def summary(daily, mask_name, block=1):
    result = []
    symbols = list(daily.symbol.unique())
    days = sorted(daily.date.unique())
    w = draws(len(days), block)
    by_symbol = {}
    for s in symbols:
        x = daily[daily.symbol == s].set_index("date").reindex(days, fill_value=0)
        by_symbol[s] = x.select_dtypes("number")
    groups = {s: [s] for s in symbols}
    groups.update(core=list(CORE), transfer=list(TRANSFER))
    for group, ss in groups.items():
        if not set(ss) <= set(symbols):
            continue
        num = np.stack([by_symbol[s].values for s in ss])
        keys = list(by_symbol[ss[0]].columns)
        stats = np.einsum("ij,sjk->sik", w, num, optimize=True)

        def values(name):
            return stats[:, :, keys.index(name)]

        n = values("n")
        base = values("static")
        proposed = values("corrected")
        for metric in ["pooled", "equal_stock"] if len(ss) > 1 else ["pooled"]:

            def reduce(x, y):
                if metric == "pooled":
                    return safe_ratio(x.sum(0), y.sum(0))
                return np.mean(safe_ratio(x, y), axis=0)

            row = dict(
                sample=mask_name,
                symbol=group,
                weight=metric,
                block=block,
                runs=int(n[:, 0].sum()),
                days=len(days),
            )
            for model in ["static", "corrected", "constant", "walk_only", "snapshot", "half"]:
                row.update(interval(reduce(values(model), n), model))
            for ref in ["static", "constant", "walk_only", "snapshot"]:
                row.update(interval(100 * reduce(values(ref) - proposed, values(ref)), "gain_vs_" + ref))
                row.update(interval(reduce(values(ref) - proposed, n), "saved_mae_vs_" + ref))
            row.update(interval(np.sqrt(reduce(values("sq_static"), n)), "rmse_static"))
            row.update(interval(np.sqrt(reduce(values("sq_corrected"), n)), "rmse_corrected"))
            row.update(interval(reduce(values("bias"), n), "bias"))
            row.update(
                interval(
                    100 * reduce(values("v_static") - values("v_corrected"), values("v_static")),
                    "volume_gain",
                )
            )
            row.update(
                interval(
                    100 * reduce(values("cap_static") - values("cap_corrected"), values("cap_static")),
                    "capped_gain",
                )
            )
            result.append(row)
    return result


def aggregate(test, predictions):
    table = test[["symbol", "date"]].copy()
    table["n"] = 1
    for name, pred in predictions.items():
        err = (pred - test.label) * 10000 / test.mid
        table[name] = np.abs(err)
        if name in ["static", "corrected"]:
            table["sq_" + name] = err**2
            table["v_" + name] = abs(err) * test.qty
            table["cap_" + name] = np.minimum(abs(err), 10)
        if name == "corrected":
            table["bias"] = err
    idx = pd.MultiIndex.from_product(
        [sorted(test.symbol.unique()), sorted(test.date.unique())], names=["symbol", "date"]
    )

    def by_day(mask):
        return table.loc[mask].groupby(["symbol", "date"]).sum().reindex(idx, fill_value=0).reset_index()

    all_rows = np.ones(len(test), bool)
    daily = by_day(all_rows)
    rows = summary(daily, "all") + summary(daily, "all", 3)
    if test.date.max() > "20250411":
        rows += summary(daily[daily.date > "20250428"], "after_april28")
    masks = {
        "buy": test.side > 0,
        "sell": test.side < 0,
        "short": test.duration <= 1,
        "long": test.duration > 1,
        "within_best": test.walk == 0,
        "walks_book": test.walk > 0,
        "no_largest_1pct": test.walk <= test.groupby("symbol").walk.transform(lambda v: v.quantile(0.99)),
        "up_to_2_ticks": (test.walk > 0) & (test.walk <= 2),
        "above_2_ticks": test.walk > 2,
    }
    for key, mask in masks.items():
        rows += summary(by_day(mask), key)
    return pd.DataFrame(rows), daily


def fit_models(train):
    from afs.execution import fit_correction

    models = {
        "corrected": fit_correction(train),
        "walk_only": fit_correction(train, ["walk"]),
        "snapshot": fit_correction(train, ["walk", "qty", "spread"]),
    }
    # Best constant proportional reduction in absolute ticks has a weighted median solution.
    x = train[train.walk > 0]
    factors = (x.label / x.walk).to_numpy()
    idx = np.argsort(factors)
    cum = np.cumsum(x.walk.to_numpy()[idx])
    factor = np.clip(factors[idx[np.searchsorted(cum, cum[-1] / 2)]], 0, 1)
    return models, float(factor)


def predictions(test, models, factor):
    from afs.execution import adjusted_walk

    return dict(
        static=test.walk,
        half=np.zeros(len(test)),
        constant=test.walk * factor,
        **{name: adjusted_walk(m, test) for name, m in models.items()},
    )


def evaluate(split):
    train = load("fit")
    if split == "test":
        train = pd.concat([train, load("validation")], ignore_index=True)
    test = load(split)
    assert train.date.max() < test.date.min() and set(train.symbol) == set(CORE)
    models, factor = fit_models(train)
    pred = predictions(test, models, factor)
    scores, daily = aggregate(test, pred)
    scores.to_csv(DEST / f"{split}_scores.csv", index=False, float_format="%.9g")
    daily.to_csv(DEST / f"{split}_days.csv", index=False, float_format="%.12g")
    if split == "test":
        models["corrected"].save_model(str(FEATURE_CACHE / "walk.cbm"))
    pd.DataFrame([dict(fit_runs=len(train), test_runs=len(test), constant_multiplier=factor)]).to_csv(
        DEST / f"{split}_fit.csv", index=False
    )
    print("Training runs", len(train), "constant multiplier", factor, flush=True)
    print(
        scores.query("sample=='all' and block==1")[
            [
                "symbol",
                "weight",
                "runs",
                "static",
                "corrected",
                "gain_vs_static",
                "gain_vs_static_lo",
                "gain_vs_static_hi",
                "gain_vs_walk_only",
                "gain_vs_snapshot",
            ]
        ]
        .round(4)
        .to_string(index=False)
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stage", choices=["prepare", "evaluate"])
    cli.add_argument("split", choices=["fit", "validation", "test"])
    cli.add_argument("--workers", type=int, default=5)
    opts = cli.parse_args()
    DEST.mkdir(parents=True, exist_ok=True)
    if opts.stage == "prepare":
        prepare(opts.split, opts.workers)
    elif opts.split == "fit":
        cli.error("Choose validation or test to evaluate")
    else:
        evaluate(opts.split)
