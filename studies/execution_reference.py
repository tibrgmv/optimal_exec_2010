"""Secondary comparison on identical runs with the original, frozen AFS calibrations."""

from multiprocessing import Pool
import numpy as np
import pandas as pd
from afs import power
from afs.book import OUT, orders, read, runs
from afs.execution import CORE, FEATURE_CACHE
from studies.moex_cost import predict
from studies.execution_cost import DEST, draws, interval, jobs


def volume_decay(book, z, rho):
    """Model 1 on the initial discrete queues. The residual consumed volume decays between prints."""
    q = book[:, :, 1].astype(float)
    start_level = np.cumsum(q, axis=1) - q
    distance = abs(book[:, :, 0] - book[:, :1, 0])

    def value(x, j):
        return (distance[j] * np.clip(x[:, None] - start_level[j], 0, q[j])).sum(1)

    count = z["count"]
    start = np.cumsum(count) - count
    vol = np.add.reduceat(z["qty"], start)
    state = np.zeros(len(count))
    cost = np.zeros(len(count))
    for k in range(count.max()):
        live = np.flatnonzero(count > k)
        i = start[live] + k
        before = state[live] * np.exp(-rho * z["dt"][i])
        state[live] = before + z["qty"][i]
        cost[live] += value(state[live], live) - value(before, live)
    return cost / vol


def reference(job):
    symbol, day = job
    tape, a = read(job)
    o, _ = orders(tape)
    z = runs(tape, o)
    df = pd.read_feather(FEATURE_CACHE / f"{symbol}{day}.feather")
    # The original series and the more stringent depth filter must give identical samples here.
    count = z["count"]
    assert np.array_equal(count, df.length)
    start = np.cumsum(count) - count
    vol = np.add.reduceat(z["qty"], start)
    np.testing.assert_array_equal(vol, df.qty)
    paid = np.add.reduceat(z["qty"] * z["paid"], start) / vol
    np.testing.assert_allclose(paid, df.label + df.spread / 2, atol=1e-8)
    np.testing.assert_allclose(z["static"], df.walk + df.spread / 2, atol=1e-8)
    tick_bp = 1e4 / z["mid"]
    i, s = o["idx"], o["sign"]
    new = np.r_[True, (np.diff(tape.t[i]) > 1) | (np.diff(s) != 0) | (np.diff(tape.segment[i]) != 0)]
    first = np.flatnonzero(new)
    b = tape.book[o["pre"][first], (s[first] < 0).astype(int)]
    total = np.add.reduceat(o["qty"], first)
    b = b[(np.diff(np.r_[first, len(i)]) >= 3) & (total <= b[:, :, 1].sum(1)) & (b[:, -1, 0] > 0)]
    np.testing.assert_allclose(volume_decay(b, z, 0), df.walk, atol=1e-8)
    row = pd.read_csv(OUT / "calibration.csv").set_index("symbol").loc[symbol]
    params = {("E", "exp"): [1 / row.rho1], ("D", "exp"): [1 / row.rho2]}
    estimates = {k: predict(z, power(row.q, row.alpha), params, k)[0] for k in ["M1", "M2"]}
    estimates["discrete_M1"] = (volume_decay(b, z, row.rho1) - df.label) * tick_bp
    estimates["static"] = (df.walk - df.label) * tick_bp
    return dict(symbol=symbol, date=day, n=len(count), **{k: np.abs(x).sum() for k, x in estimates.items()})


def main():
    with Pool(5) as pool:
        daily = pd.DataFrame(pool.map(reference, [j for j in jobs("test") if j[0] in CORE], chunksize=1))
    base = pd.read_csv(DEST / "test_days.csv", dtype={"date": str})
    d = daily.merge(
        base[["date", "symbol", "corrected", "static", "n"]], on=["date", "symbol"], validate="one_to_one"
    )
    assert len(d) == len(daily)
    np.testing.assert_allclose(d.static_x, d.static_y)
    np.testing.assert_array_equal(d.n_x, d.n_y)
    rows = []
    for symbol in [*CORE, "pooled"]:
        block = d if symbol == "pooled" else d[d.symbol == symbol]
        m = block.groupby("date").sum(numeric_only=True)
        w = draws(len(m))
        n = w @ m.n_x.values
        corrected = w @ m.corrected.values / n
        for model in ["M1", "M2", "discrete_M1", "static_x"]:
            ref = w @ m[model].values / n
            rows.append(
                dict(
                    symbol=symbol,
                    benchmark=model.removesuffix("_x"),
                    runs=int(n[0]),
                    **interval(ref, "mae_bp"),
                    **interval(corrected, "corrected_bp"),
                    **interval(ref - corrected, "mae_difference_bp"),
                )
            )
    pd.DataFrame(rows).to_csv(DEST / "reference.csv", index=False, float_format="%.9g")


if __name__ == "__main__":
    main()
