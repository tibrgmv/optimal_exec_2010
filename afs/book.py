"""MOEX top-ten snapshot reader. No network access. Prices in export ticks."""

from pathlib import Path
import csv
import numpy as np
import pyarrow as pa
import pyarrow.csv as pc
import pyarrow.feather as pf

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "cache/study5"
OUT = ROOT / "results/study5"
SYMS = ("YDEX", "SFIN", "GEMC")
BOOK = [f"{s}{i}_{v}" for s in ("ask", "bid") for i in range(1, 11) for v in ("price", "volume")]
TRADE = ["trade_dir", "trade_price", "trade_size"]


def jobs(split):
    with (ROOT / "studies/study5_days.csv").open() as f:
        return [(s, r["date"]) for r in csv.DictReader(f) if r["split"] == split for s in SYMS]


def convert(job):
    sym, day = job
    CACHE.mkdir(exist_ok=True, parents=True)
    file = CACHE / f"{sym}{day}.feather"
    source = ROOT / "data/moex" / f"{sym} TQBR" / f"{sym} TQBR_{day}.csv"
    if file.exists() and file.stat().st_mtime >= source.stat().st_mtime:
        return job
    cols = {"timestamp": pa.timestamp("ns"), **dict.fromkeys(BOOK + TRADE, pa.int32())}
    table = pc.read_csv(
        source,
        read_options=pc.ReadOptions(use_threads=False, block_size=4 << 20),
        convert_options=pc.ConvertOptions(include_columns=list(cols), column_types=cols),
    )
    if any(c.null_count for c in table.columns):
        raise ValueError(f"Missing fields in {source}")
    tmp = file.with_suffix(".tmp")
    pf.write_feather(table, tmp, compression="zstd", compression_level=1)
    tmp.replace(file)
    return job


from dataclasses import dataclass
from scipy.spatial import cKDTree

START, END = 10 * 3600 + 600, 18 * 3600 + 30 * 60
CLOCK = np.array([0.001, 0.003, 0.01, 0.03, 0.1, 0.3, 1.0, 3.0, 10.0, 30.0, 60.0, 180.0, 600.0, 1800.0])
UPDATES = np.array([1, 3, 10, 30, 100, 300, 1000, 3000, 10000])


@dataclass
class Tape:
    t: np.ndarray
    book: np.ndarray  # row, side (ask first), visible level, (price, lots)
    side: np.ndarray
    price: np.ndarray
    size: np.ndarray
    segment: np.ndarray

    @property
    def spread(self):
        return self.book[:, 0, 0, 0] - self.book[:, 1, 0, 0]

    def asof(self, t):
        return np.maximum(self.t.searchsorted(t, side="right") - 1, 0)


def read(job):
    sym, day = job
    tab = pf.read_table(CACHE / f"{sym}{day}.feather", use_threads=False)
    ns = tab["timestamp"].to_numpy().astype("int64")
    if (np.diff(ns) < 0).any() or (ns // 86400000000000 != ns[0] // 86400000000000).any():
        raise ValueError(f"Unordered or multi-day export {job}")
    t = ns % 86400000000000 / 1e9
    start, end = t.searchsorted([START, END])
    t = t[start:end]
    tab = tab.slice(start, end - start)
    b = np.column_stack([tab[c].to_numpy() for c in BOOK]).reshape(-1, 2, 10, 2)
    s, p, v = (tab[c].to_numpy() for c in TRADE)
    valid = (b[:, 0, 0, 0] > b[:, 1, 0, 0]) & (b[:, 1, 0, 0] > 0) & (b[:, :, 0, 1] > 0).all(1)
    seg = np.cumsum((~valid) | np.r_[True, np.diff(t) > 120])
    audit = dict(
        rows=len(t),
        crossed=int((b[:, 0, 0, 0] <= b[:, 1, 0, 0]).sum()),
        invalid=int((~valid).sum()),
        ties=int((np.diff(t) == 0).sum()),
        first=t[0],
        last=t[-1],
        gaps=int((np.diff(t) > 120).sum()),
        median_update_ms=np.median(np.diff(t)) * 1000,
        min_update_ns=round(1e9 * np.diff(t)[np.diff(t) > 0].min()),
    )
    if not valid.all():
        t, b, s, p, v, seg = (a[valid] for a in (t, b, s, p, v, seg))
    return Tape(t, b, s, p, v, seg), audit


def walk(levels, size):
    """Fill at visible prices. Equality consumes a level. Never extend the last queue."""
    q = levels[:, :, 1]
    cum = np.cumsum(q, axis=1)
    lots = np.clip(size[:, None] - (cum - q), 0, q)
    n = (cum <= size[:, None]).sum(1)
    next_price = levels[np.arange(len(n)), np.minimum(9, n), 0]
    vwap = (levels[:, :, 0] * lots).sum(1) / size
    return n, next_price, vwap, lots


def orders(tape):
    """Combine prints with identical timestamp and direction. Keep last snapshot at that time."""
    t, b = tape.t, tape.book
    i = np.flatnonzero((tape.side != 0) & (tape.size > 0))
    i = i[i > 0]
    first = np.flatnonzero(np.r_[True, (np.diff(t[i]) != 0) | (np.diff(tape.side[i]) != 0)])
    qty = np.add.reduceat(tape.size[i], first)
    px = np.add.reduceat(tape.price[i].astype(float) * tape.size[i], first) / qty
    side = tape.side[i[first]]
    start = t.searchsorted(t[i[first]]) - 1
    end = tape.asof(t[i[first]])
    ok = (start >= 0) & (tape.segment[start] == tape.segment[end])
    # Opposite directions at the same timestamp are ambiguous.
    clashes = np.diff(end) == 0
    ok &= ~(np.r_[False, clashes] | np.r_[clashes, False])
    before, after, s, q, p = [a[ok] for a in (start, end, side, qty, px)]
    h = (s < 0).astype(int)
    pre, post = b[before, h], b[after, h]
    best = pre[:, 0, 0]
    d = s * (post[:, 0, 0] - best)
    n, predicted, vwap, lots = walk(pre, q)
    visible = (n < 10) & (predicted > 0)
    # Compare displayed depletion at all touched prices, including the partial last level.
    remaining = ((pre[:, :, None, 0] == post[:, None, :, 0]) * post[:, None, :, 1]).sum(2)
    missing = np.minimum(lots, np.maximum(0, pre[:, :, 1] - remaining)).sum(1)
    swept = ((s[:, None] * (post[:, 0, None, 0] - pre[:, :, 0]) > 0) & (pre[:, :, 1] > 0)).sum(1)
    gap = (pre[:, :, 1] * (np.arange(10) < swept[:, None])).sum(1)
    event = (d > 0) & (gap > 0) & (q >= pre[:, 0, 1]) & (swept < 10)
    check = event & visible
    audit = dict(
        orders=len(q),
        ambiguous=int((~ok).sum()),
        events=int(event.sum()),
        displaced=int((d > 0).sum()),
        beyond=int((~visible).sum()),
        best_hits=int((p == best).sum()),
        volume=int(q.sum()),
        unexplained=int((q - missing).sum()),
        verified=int(check.sum()),
        correct=int((check & (predicted == post[:, 0, 0])).sum()),
        price_checked=int(visible.sum()),
        vwap_ok=int((visible & (abs(p - vwap) <= 1)).sum()),
        quoted_sweeps=int(((n > 0) & visible).sum()),
        sweep_correct=int(((n > 0) & visible & (predicted == post[:, 0, 0])).sum()),
    )
    return dict(pre=before, idx=after, sign=s, qty=q, px=p, d=d, levels=swept, gap=gap, event=event), audit


def profile(tape):
    """Uniform one-second sampling. The first ten tick bins are observable with ten levels."""
    grid = np.arange(np.ceil(tape.t[0]), tape.t[-1])
    ix = tape.asof(grid)
    ix = ix[grid - tape.t[ix] < 120]
    b = tape.book[ix]
    depth = np.zeros((2, 10))
    for h, sign in enumerate([1, -1]):
        k = sign * (b[:, h, :, 0] - b[:, h, :1, 0])
        ok = (k >= 0) & (k < 10) & (b[:, h, :, 1] > 0)
        depth[h] = np.bincount(k[ok].astype(int), weights=b[:, h, :, 1][ok], minlength=10) / len(ix)
    return depth, dict(
        seconds=len(ix),
        spread=tape.spread[ix].mean(),
        one_tick=(tape.spread[ix] == 1).mean(),
        mid=b[:, :, 0, 0].mean(),
        noise=np.std(np.diff(b[:, :, 0, 0].mean(1))),
    )


def match(tape, times, base, sign, strict=False, exclusion=60.0):
    """Nearest eligible half-second control inside explicit time, spread and queue calipers."""
    grid = np.arange(np.ceil(tape.t[0]), tape.t[-1], 0.5)
    idx = tape.asof(grid)
    clean = (grid - tape.t[idx] < 2) & (tape.side[idx] == 0)
    idx, grid = idx[clean], grid[clean]
    result = np.full(len(times), -1.0)
    sp = tape.spread
    for h, sgn in enumerate([1, -1]):
        take = np.flatnonzero(sign == sgn)
        if not len(take) or not len(grid):
            continue

        def features(x, j):
            return np.column_stack(
                [
                    x / (450 if strict else 900),
                    np.log(sp[j]) / np.log(2),
                    np.log(tape.book[j, h, 0, 1]) / np.log(1.5 if strict else 2),
                ]
            )

        # Target controls away from the sweep. Enforce the physical calipers again below.
        target = features(times[take], base[take])
        span = 450 if strict else 900
        direction = np.where(np.arange(len(take)) % 2 == 0, -1.0, 1.0)
        aim = times[take] + direction * span * 0.65
        aim = np.where((aim < grid[0]) | (aim > grid[-1]), times[take] - direction * span * 0.65, aim)
        target[:, 0] = aim / span
        dist, k = cKDTree(features(grid, idx)).query(target, k=32, distance_upper_bound=1.000001, p=np.inf)
        g = grid[k.clip(max=len(grid) - 1)]
        dt = abs(g - times[take, None])
        ok = np.isfinite(dist) & (dt > exclusion) & (dt <= span)
        good = ok.any(1)
        result[take[good]] = g[good, ok.argmax(1)[good]]
    matched = result >= 0
    lag = abs(result[matched] - times[matched])
    assert np.all((lag > exclusion) & (lag <= (450 if strict else 900)))
    return result


def band(levels, origin, width, sign):
    """Displayed lots on [origin, origin + width) in signed price coordinates."""
    x = sign[..., None] * (levels[..., 0] - origin[..., None])
    lots = (levels[..., 1] * ((x >= 0) & (x < width[..., None]))).sum(-1).astype(float)
    return np.where((x[..., -1] >= width - 1) & (levels[..., -1, 0] > 0), lots, np.nan)


def response(tape, time, base, sign, width, clock=CLOCK, updates=UPDATES):
    """Rows unavailable at the horizon or across a gap are censored, never carried overnight."""
    h = (sign < 0).astype(int)
    t, b = tape.t, tape.book
    end = np.column_stack((tape.asof(time[:, None] + clock), tape.asof(time)[:, None] + updates))
    valid = end < len(t)
    valid[:, : len(clock)] &= time[:, None] + clock <= t[-1]
    end = end.clip(max=len(t) - 1)
    valid &= tape.segment[end] == tape.segment[base, None]
    valid[:, : len(clock)] &= time[:, None] + clock - t[end[:, : len(clock)]] <= 120
    hit = b[base, h, 0, 0]
    opp = b[base, 1 - h, 0, 0]
    gap = band(b[base, h], hit, width, sign)
    future = b[end, h[:, None]]
    dh = sign[:, None] * (future[:, :, 0, 0] - hit[:, None])
    delta = b[end, 1 - h[:, None], 0, 0] - opp[:, None]
    do = sign[:, None] * delta
    fixed = gap[:, None] - band(future, hit[:, None], width[:, None], sign[:, None])
    moving = gap[:, None] - band(future, hit[:, None] + delta, width[:, None], sign[:, None])
    return np.where(valid[:, :, None], np.stack((dh, do, fixed, moving), axis=2), np.nan)


def aligned(tape, times, base, sign, width, strict=False, exclusion=60.0, **grid):
    """Match controls independently for real and shifted anchors."""
    control = match(tape, times, base, sign, strict, exclusion)
    ok = control >= 0
    y = response(tape, times, base, sign, width, **grid)
    c = np.full_like(y, np.nan)
    c[ok] = response(tape, control[ok], tape.asof(control[ok]), sign[ok], width[ok], **grid)
    return y, y - c, control


def prior_vol(tape, base):
    mid = tape.book[:, :, 0, 0].mean(1)
    rv = np.cumsum(np.r_[0.0, np.diff(mid) ** 2])
    start = tape.asof(tape.t[base] - 60)
    valid = (tape.t[base] >= tape.t[0] + 60) & (tape.segment[start] == tape.segment[base])
    return np.where(valid, np.sqrt(rv[base] - rv[start]), np.nan)


def runs(tape, o):
    """Consecutive, same-side prints with <=1 second between groups. Return ragged arrays."""
    i, s, q, p = [o[k] for k in ("idx", "sign", "qty", "px")]
    t = tape.t[i]
    new = np.r_[True, (np.diff(t) > 1) | (np.diff(s) != 0) | (np.diff(tape.segment[i]) != 0)]
    ident = new.cumsum() - 1
    count = np.bincount(ident)
    start = np.flatnonzero(new)
    j = o["pre"][start]
    pre = tape.book[j, (s[start] < 0).astype(int)]
    total = np.bincount(ident, weights=q)
    ok = (count >= 3) & (total <= pre[:, :, 1].sum(1)) & (pre[:, -1, 0] > 0)
    keep = ok[ident]
    mid = tape.book[j, :, 0, 0].mean(1)
    signed = (p - mid[ident]) * s
    spread = tape.spread[j] / 2
    static = (pre[:, :, 0] - mid[:, None]) * s[start, None]
    fill = walk(pre[ok], total[ok])[3]
    return dict(
        count=count[ok],
        qty=q[keep],
        dt=np.where(new, 0, np.r_[0.0, np.diff(t)])[keep],
        paid=signed[keep],
        half=spread[ok],
        mid=mid[ok],
        static=(static[ok] * fill).sum(1) / total[ok],
        candidates=(count >= 3).sum(),
    )


def extract(job):
    sym, day = job
    tape, a = read(job)
    o, checks = orders(tape)
    f, shape = profile(tape)
    order = np.flatnonzero(o["event"])
    i, j, s, q, d, n, g = [o[k][order] for k in ("idx", "pre", "sign", "qty", "d", "levels", "gap")]
    h = (s < 0).astype(int)
    time = tape.t[i]
    pre = tape.book[j, h]
    signed = s[:, None] * (pre[:, :, 0] - pre[:, :1, 0])
    dep = (pre[:, :, 1] * (signed < 5)).sum(1)
    all_times = tape.t[o["idx"]]
    left = time - np.r_[-np.inf, all_times][order]
    right = np.r_[all_times, np.inf][order + 1] - time
    same = np.r_[o["sign"], 0][order + 1] == s
    group = tape.segment[i]
    seg_start = tape.t[tape.segment.searchsorted(group)]
    seg_end = tape.t[tape.segment.searchsorted(group, side="right") - 1]
    quiet = np.minimum.reduce([left, right, time - seg_start, seg_end - time])
    raw, adj, ctrl = aligned(tape, time, j, s, d)
    _, tight, _ = aligned(tape, time, j, s, d, True)
    rng = np.random.default_rng(int(day))
    shift = rng.uniform(120, 300, len(i)) * rng.choice([-1, 1], len(i))
    shifted = time + shift
    shifted = np.where((shifted < tape.t[0]) | (shifted > tape.t[-1]), time - shift, shifted)
    placebo_j = tape.asof(shifted)
    _, placebo, _ = aligned(tape, shifted, placebo_j, s, d)
    placebok = (tape.side[placebo_j] == 0) & (shifted - tape.t[placebo_j] < 2)
    placebo[~placebok] = np.nan
    ctrl_idx = tape.asof(ctrl)
    flow = refill(tape.t, tape.book, tape.side, tape.size, tape.segment, i, time, s, d)
    cf = refill(tape.t, tape.book, tape.side, tape.size, tape.segment, ctrl_idx, ctrl, s, d)
    cf[ctrl < 0] = np.nan
    a.update(checks, **shape, matched=int((ctrl >= 0).sum()))
    result = dict(
        time=time,
        side=s,
        q=q,
        d=d,
        levels=n,
        gap=g,
        spread=tape.spread[j],
        profile=pre,
        depth5=dep,
        best=pre[:, 0, 1],
        vol=prior_vol(tape, j),
        quiet=quiet,
        continuation=same & (right <= 1),
        raw=raw,
        adj=adj,
        tight=tight,
        placebo=placebo,
        flow=flow,
        net=flow - cf,
        shape=f,
        control=ctrl,
    )
    result.update({"audit_" + k: v for k, v in a.items()})
    result.update({"run_" + k: v for k, v in runs(tape, o).items()})
    result["schema"] = 3
    np.savez(CACHE / f"{sym}{day}.v3.npz", **result)
    return job, len(i)


from numba import njit

FLOW_T = np.array([0.01, 0.1, 1.0])


@njit(cache=True)
def refill(t, b, side, size, segment, idx, times, sign, width):
    """Positive and net displayed flow, correcting for new trades by walking the prior book.

    Columns: net in gap, old best, interior, new-best neighbour inside gap,
    first two ticks beyond gap, first positive location (0 old, 1 middle, 2 far),
    first positive size, initial level count with simultaneous positive flow.
    """
    out = np.zeros((len(idx), len(FLOW_T), 8))
    out[:, :, 5] = -1
    for e in range(len(idx)):
        s = sign[e]
        h = int(s < 0)
        start = idx[e]
        base = start
        if times[e] == t[start] and side[start] != 0:
            while base > 0 and t[base] == times[e]:
                base -= 1
        origin = b[base, h, 0, 0]
        w = width[e]
        j = start + 1
        observable = True
        for z, dt in enumerate(FLOW_T):
            stop = times[e] + dt
            while j < len(t) and t[j] <= stop:
                if segment[j] != segment[base]:
                    observable = False
                # A price outside the last quoted level has unknown volume.
                for k in (j - 1, j):
                    if s * (b[k, h, 9, 0] - origin) < w + 1 or b[k, h, 9, 0] <= 0:
                        observable = False
                if observable:
                    rem = size[j] if side[j] == s else 0
                    changes = np.zeros(4)
                    positives = 0
                    first = -1
                    amount = 0.0
                    # Evaluate each distinct old or newly displayed price once.
                    for row in (j - 1, j):
                        for l in range(10):
                            price = b[row, h, l, 0]
                            x = s * (price - origin)
                            q = b[row, h, l, 1]
                            executed = 0
                            if row == j - 1:
                                executed = min(rem, q)
                                rem -= executed
                            if x < 0 or x > w + 1:
                                continue
                            other = 0
                            for m in range(10):
                                if b[2 * j - 1 - row, h, m, 0] == price:
                                    other = b[2 * j - 1 - row, h, m, 1]
                                    break
                            if row == j and other > 0:
                                continue
                            delta = other - q + executed if row == j - 1 else q
                            loc = 3 if x >= w else (0 if x == 0 else (2 if x == w - 1 else 1))
                            changes[loc] += delta
                            if delta > 0 and loc != 3:
                                positives += 1
                                first = loc
                                amount += delta
                    for m in range(4):
                        out[e, z, m + 1] += changes[m]
                        if m < 3:
                            out[e, z, 0] += changes[m]
                    if positives and out[e, z, 5] < 0:
                        out[e, z, 5], out[e, z, 6], out[e, z, 7] = first, amount, positives
                j += 1
            if not observable or stop > t[-1]:
                out[e, z:, :] = np.nan
                break
    return out
