"""Cost of an observed same-side run, conditioned on an assumed initial order size.

The feature builder cannot see prices, quotes, sizes or timestamps from the run.
Direction and total quantity are supplied as hypothetical instructions.
"""

import numpy as np
import pandas as pd
from afs.book import read, orders, walk, CACHE
from catboost import CatBoostRegressor

CORE = ("YDEX", "SFIN", "GEMC")
TRANSFER = ("MTSS", "BANE")
FEATURE_CACHE = CACHE / "execution"


def state(tape, pre, side, quantity):
    """Only the last complete pre-run snapshot enters the features."""
    h = (side < 0).astype(int)
    a = tape.book[pre, h]
    b = tape.book[pre, 1 - h]
    ask = a[:, 0, 0]
    bid = b[:, 0, 0]
    x = side[:, None] * (a[:, :, 0] - ask[:, None])
    v = a[:, :, 1].astype(float)
    spread = side * (ask - bid)
    mid = (ask + bid) * 0.5
    if np.any(quantity <= 0) or np.any(quantity > v.sum(1)):
        raise ValueError("Positive quantity within the ten visible levels required")
    n, _, _, fill = walk(a, quantity)
    slippage = (fill * x).sum(1) / quantity
    # Cost of walking the last occupied level, including exact queue exhaustion.
    edge = (fill > 0).sum(1) - 1
    return pd.DataFrame(
        dict(
            mid=mid,
            qty=quantity,
            walk=slippage,
            spread=spread,
            gap=x[:, 1],
            load1=quantity / v[:, 0],
            load3=quantity / v[:, :3].sum(1),
            load10=quantity / v.sum(1),
            reach=x[:, -1],
            levels=n,
            cost_fraction=slippage / (slippage + spread),
            marginal=fill[np.arange(len(x)), edge] / v[np.arange(len(x)), edge],
        )
    )


def extract_runs(tape, gap=1.0, min_prints=3):
    """One row per maximal same-direction run. Never splice at an invalid quote."""
    if np.count_nonzero(tape.side) < min_prints:
        return pd.DataFrame(columns=["mid", "qty", *FEATURES, "label", "side", "length", "duration"]), 0
    o, _ = orders(tape)
    idx, sign, q, price = (o[k] for k in ("idx", "sign", "qty", "px"))
    t = tape.t[idx]
    new = np.r_[True, (np.diff(t) > gap) | (np.diff(sign) != 0) | (np.diff(tape.segment[idx]) != 0)]
    start = np.flatnonzero(new)
    count = np.diff(np.r_[start, len(idx)])
    size = np.add.reduceat(q, start)
    s = sign[start]
    j = o["pre"][start]
    book = tape.book[j]
    valid = (
        (book > 0).all(axis=(1, 2, 3))
        & (np.diff(book[:, 0, :, 0], axis=1) > 0).all(1)
        & (np.diff(book[:, 1, :, 0], axis=1) < 0).all(1)
    )
    depth = book[np.arange(len(j)), (s < 0).astype(int), :, 1].sum(1)
    keep = (count >= min_prints) & valid & (size <= depth)
    f = state(tape, j[keep], s[keep], size[keep])
    f["label"] = s[keep] * (np.add.reduceat(q * price, start)[keep] / size[keep] - f.mid) - f.spread * 0.5
    f["side"] = s[keep]
    f["length"] = count[keep]
    f["duration"] = (t[start + count - 1] - t[start])[keep]
    return f, int((count >= min_prints).sum())


def build(job):
    sym, day = job
    tape, a = read(job)
    frame, candidates = extract_runs(tape)
    frame["symbol"] = sym
    frame["date"] = day
    FEATURE_CACHE.mkdir(parents=True, exist_ok=True)
    file = FEATURE_CACHE / f"{sym}{day}.feather"
    frame.to_feather(file)
    return dict(
        symbol=sym,
        date=day,
        runs=len(frame),
        candidates=candidates,
        rows=a["rows"],
        start_s=a["first"],
        end_s=a["last"],
        invalid=a["invalid"],
        gaps=a["gaps"],
    )


# These columns alone enter the forecast. All are invariant to price translation,
# side reflection and a common change in the unit used to measure volume.
FEATURES = [
    "walk",
    "spread",
    "gap",
    "load1",
    "load3",
    "load10",
    "reach",
    "levels",
    "cost_fraction",
    "marginal",
]


def fit_correction(frame, features=FEATURES):
    """Fit a conditional median in ticks, giving one unit of weight to each run.

    Scaling the target by 1+walk keeps it well-behaved at zero. The same factor in
    the observation weights restores the absolute error in original tick units.
    """
    scale = 1 + frame.walk
    target = (frame.walk - frame.label) / scale
    model = CatBoostRegressor(
        loss_function="MAE",
        iterations=350,
        depth=7,
        learning_rate=0.09,
        thread_count=6,
        random_seed=31,
        allow_writing_files=False,
        verbose=False,
    )
    model.fit(frame[features], target, sample_weight=scale)
    return model


def adjusted_walk(model, frame):
    """Refuse to predict savings beyond the displayed walk, or a negative walk."""
    reduction = model.predict(frame[model.feature_names_], thread_count=4) * (1 + frame.walk)
    return np.clip(frame.walk - reduction, 0.0, frame.walk)


def quote(model, levels, side, quantity):
    """Forecast VWAP and signed cost in bp for one proposed run from an initial snapshot.

    levels is a (2,10,2) array of ask, bid queues, best first, in integer ticks and lots.
    """
    from types import SimpleNamespace

    b = np.asarray(levels, dtype=float)
    if b.shape != (2, 10, 2) or not np.isfinite(b).all() or (b <= 0).any():
        raise ValueError("Expected positive price and volume at ten levels per side")
    if side not in (-1, 1) or not np.isfinite(quantity) or quantity <= 0:
        raise ValueError("Side must be +1 or -1 and quantity must be positive")
    if b[0, 0, 0] <= b[1, 0, 0] or np.any(np.diff(b[0, :, 0]) <= 0) or np.any(np.diff(b[1, :, 0]) >= 0):
        raise ValueError("Crossed or unordered snapshot")
    frame = state(SimpleNamespace(book=b[None]), np.array([0]), np.array([side]), np.array([quantity]))
    impact = float(adjusted_walk(model, frame).iloc[0])
    mid = frame.mid.iloc[0]
    cost = frame.spread.iloc[0] / 2 + impact
    return dict(
        vwap_ticks=float(mid + side * cost),
        cost_bp=float(cost * 1e4 / mid),
        static_bp=float((frame.spread.iloc[0] / 2 + frame.walk.iloc[0]) * 1e4 / mid),
    )
