"""Impact of a stream of signed flow q_t under both recovery modes of the paper, on one grid of parameters.

Shape: price impact I = h(E) = sign(E) * ((1 + |E|/E0)^c - 1): linear below E0, power c above (the paper's family (34)).
Between bars the state decays by the factor a in the space u = sign(E) * ((1 + |E|/E0)^kappa - 1):
kappa = 1 decays the volume E (Model 1), kappa = c decays the price impact I (Model 2).
"""
import itertools
import numpy as np

HORIZONS = (1, 6, 30, 180)                               # bars of 10 s: 10 s, 1 min, 5 min, 30 min
C = (0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0)
E0 = (1e-9, 3e-6, 1e-5, 3e-5, 1e-4, 3e-4, 1e-3, 3e-3, 1e-2, 3e-2, 1e-1) # in units of a day's volume; 1e-9 is a pure power law
HALF = (10, 30, 60, 120, 300, 900, 1800, 3600, 7200, 21600, 86400, np.inf) # half-life in seconds
GRID = np.array([(c, e, h, m) for c, e, h, m in itertools.product(C, E0, HALF, (1, 2))])


def impact_paths(q, grid=GRID, bar=10):
    """Yields the vector of impacts (one per grid row, up to the scale lambda) after each bar."""
    c, e0, half, mode = grid.T
    kap, a = np.where(mode == 1, 1.0, c), 0.5 ** (bar / half)
    u = np.zeros(len(grid))
    for x in q:
        u *= a
        E = np.sign(u) * e0 * ((1 + np.abs(u)) ** (1 / kap) - 1) + x
        s, base = np.sign(E), 1 + np.abs(E) / e0
        u = s * (base ** kap - 1)
        yield s * (base ** c - 1)


def sufficient_stats(p, q, sig, day, grid=GRID, horizons=HORIZONS):
    """Per day, grid row and horizon: sums of x*y and x*x, and per day and horizon y*y,
    where y = price change over the horizon / daily volatility and x = change of model impact."""
    D, G, H, L = day.max() + 1, len(grid), len(horizons), max(horizons) + 1
    sxy, sxx, syy, ring = np.zeros((D, G, H)), np.zeros((D, G, H)), np.zeros((D, H)), np.zeros((L, G))
    for t, I in enumerate(impact_paths(q, grid)):
        ring[t % L] = I
        for j, h in enumerate(horizons):
            if t >= h:
                x, y, d = I - ring[(t - h) % L], (p[t] - p[t - h]) / sig[t - h], day[t - h]
                sxy[d, :, j] += x * y
                sxx[d, :, j] += x * x
                syy[d, j] += y * y
    return sxy, sxx, syy


def gram_stats(p, q, sig, day, grid, horizons=HORIZONS):
    """As sufficient_stats, but with all cross products x_i * x_j, to fit sums of several impact states."""
    D, G, H, L = day.max() + 1, len(grid), len(horizons), max(horizons) + 1
    sxy, sxx, syy, ring = np.zeros((D, H, G)), np.zeros((D, H, G, G)), np.zeros((D, H)), np.zeros((L, G))
    for t, I in enumerate(impact_paths(q, grid)):
        ring[t % L] = I
        for j, h in enumerate(horizons):
            if t >= h:
                x, y, d = I - ring[(t - h) % L], (p[t] - p[t - h]) / sig[t - h], day[t - h]
                sxy[d, j] += x * y
                sxx[d, j] += np.outer(x, x)
                syy[d, j] += y * y
    return sxy, sxx, syy
