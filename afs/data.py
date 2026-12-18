"""Binance spot 1-second klines -> 10-second bars of log price and signed taker flow.
    python -m afs.data            # download and cache (about 400 MB of zips, 3 symbols x 61 days)
"""
import io, os, urllib.request, zipfile
import numpy as np
import pandas as pd

ROOT = "data/binance"
URL = "https://data.binance.vision/data/spot/daily/klines/{s}/1s/{s}-1s-{d}.zip"
SYMBOLS, DAYS, BAR = ("BTCUSDT", "ETHUSDT", "SOLUSDT"), pd.date_range("2026-09-01", "2026-10-31"), 10


def day(sym, d):
    """One day: 8640 bars of (log close, signed base volume, base volume)."""
    path = f"{ROOT}/{sym}/{d:%Y-%m-%d}.zip"
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        urllib.request.urlretrieve(URL.format(s=sym, d=f"{d:%Y-%m-%d}"), path)
    with zipfile.ZipFile(path) as z:
        k = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), header=None, usecols=[0, 4, 5, 9]).to_numpy()
    sec = ((k[:, 0] - k[0, 0] // 86_400_000_000 * 86_400_000_000) // 1_000_000).astype(int)   # microsecond stamps
    close, vol, buy = (np.full(86400, np.nan) for _ in range(3))
    close[sec], vol[sec], buy[sec] = k[:, 1], k[:, 2], k[:, 3]
    close = pd.Series(close).ffill().bfill().to_numpy()
    vol, buy = np.nan_to_num(vol), np.nan_to_num(buy)
    bar = lambda x: x.reshape(-1, BAR)
    return np.log(bar(close)[:, -1]), bar(2 * buy - vol).sum(1), bar(vol).sum(1)


def load(sym):
    """Arrays over all days: log price p, flow q / previous day's volume, daily volatility scale, day index."""
    cache = f"{ROOT}/{sym}.npz"
    if not os.path.exists(cache):
        p, q, v = (np.array(x) for x in zip(*[day(sym, d) for d in DAYS]))
        np.savez_compressed(cache, p=p, q=q, v=v)
    z = np.load(cache)
    p, q, v = z["p"], z["q"], z["v"]
    r = np.diff(p.ravel(), prepend=p[0, 0]).reshape(p.shape)
    sig, V = r.std(1) * np.sqrt(p.shape[1]), v.sum(1)
    n = p.shape[1]                                      # day d is scaled by day d-1; the first day is dropped
    return (p[1:].ravel(), (q[1:] / V[:-1, None]).ravel(), np.repeat(sig[:-1], n), np.repeat(np.arange(len(V) - 1), n))


if __name__ == "__main__":
    for s in SYMBOLS:
        p, q, sig, d = load(s)
        print(s, len(p), "bars", d.max() + 1, "days; 10s |flow|/day volume: median", np.median(np.abs(q)), "p99", np.quantile(np.abs(q), .99))
