"""Recompute the forecasts from the saved model, audit the two pre-specified walk bins."""

import numpy as np
import pandas as pd
from catboost import CatBoostRegressor
from afs.execution import CORE, TRANSFER, FEATURE_CACHE, FEATURES, adjusted_walk
from studies.execution_cost import DEST, draws, interval, load, safe_ratio


def check():
    data = load("test")
    model = CatBoostRegressor().load_model(str(FEATURE_CACHE / "walk.cbm"))
    assert model.feature_names_ == FEATURES
    pred = adjusted_walk(model, data)
    assert np.all((0 <= pred) & (pred <= data.walk))
    data["corrected"] = abs(pred - data.label) * 1e4 / data.mid
    data["static"] = abs(data.walk - data.label) * 1e4 / data.mid
    pairs = ["symbol", "date"]
    index = pd.MultiIndex.from_product(
        [sorted(data.symbol.unique()), sorted(data.date.unique())], names=pairs
    )

    def sums(x):
        return x.groupby(pairs)[["static", "corrected"]].sum().reindex(index, fill_value=0)

    saved = pd.read_csv(DEST / "test_days.csv", dtype={"date": str}).set_index(pairs).reindex(index)
    np.testing.assert_allclose(sums(data), saved[["static", "corrected"]], atol=1e-8)
    rows = []
    for group, stocks in [("core", CORE), ("transfer", TRANSFER)]:

        def array(x):
            return np.stack([sums(x).loc[s].to_numpy() for s in stocks])

        all_runs = array(data)
        high = array(data[data.walk > 2])
        low = array(data[(data.walk > 0) & (data.walk <= 2)])
        n = high.shape[1]
        w = draws(n)
        for key in ["pooled", "equal_stock"]:

            def gain(x, w):
                v = np.einsum("ij,sjk->sik", w, x)
                if key == "pooled":
                    v = v.sum(0, keepdims=True)
                return 100 * (1 - safe_ratio(v[:, :, 1], v[:, :, 0])).mean(0)

            loo = gain(all_runs, 1 - np.eye(n))
            contrast = gain(high, w) - gain(low, w)
            rows.append(
                dict(
                    group=group,
                    weight=key,
                    drop_day_min=loo.min(),
                    drop_day_max=loo.max(),
                    positive_days=(gain(all_runs, np.eye(n)) > 0).sum(),
                    **interval(contrast, "high_minus_low_pp")
                )
            )
    pd.DataFrame(rows).to_csv(DEST / "sensitivity.csv", index=False, float_format="%.9g")


if __name__ == "__main__":
    check()
