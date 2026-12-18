"""Known-truth check of the short-horizon displacement test on synthetic snapshot tapes."""

import numpy as np
from scipy.optimize import minimize_scalar
from afs.book import Tape, CLOCK, orders, aligned
from studies.moex_stats import elasticity, save

SHORT = CLOCK[:7]
WIDTH = np.array([1, 2, 4, 8])


def path(f, mode, width, tau, t=SHORT):
    """Piecewise constant shape in each tick bin, exact propagation between orders."""
    x = np.arange(11)
    F = np.r_[0.0, np.cumsum(f)]
    a = np.exp(-t / tau)
    if mode == 1:
        return np.interp(np.interp(width, x, F)[:, None] * a, F, x)
    return width[:, None] * a


def identify(f, average):
    if np.ptp(elasticity(f)) < 1e-8:
        return 0

    def loss(model):
        def objective(log_tau):
            y = path(f, model, WIDTH, np.exp(log_tau))
            return np.mean((average - y) ** 2)

        return minimize_scalar(objective, bounds=(-7, 4), method="bounded").fun

    return 1 if loss(1) < loss(2) else 2


def simulate(f, mode, noise, n, seed):
    """Independent recoveries, a random small print and a diffusing reference in each trial.

    A trial includes a quiet control interval with the same initial depth and spread.
    Initial orders walk the exact displayed queues. The latent refill follows the model
    between prints. Only rounded quotes and remaining displayed volume enter extraction.
    """
    rng = np.random.default_rng(seed)
    f = np.asarray(f, float)
    F = np.r_[0.0, np.cumsum(f)]
    x = np.arange(11)
    w = rng.choice(WIDTH, n)
    tau = 0.25
    d = path(f, mode, w, tau)
    # A second small aggressive print may arrive on the hit side, then also decays.
    k = rng.integers(1, len(SHORT), n)
    amount = rng.uniform(0.01, 0.18, n) * f[0] * (rng.random(n) < 0.2)
    for j in range(1, len(SHORT)):
        prev = d[:, j - 1]
        a = np.exp(-(SHORT[j] - SHORT[j - 1]) / tau)
        state = np.interp(np.interp(prev, x, F) * a, F, x) if mode == 1 else prev * a
        d[:, j] = np.interp(np.interp(state, x, F) + amount * (k == j), F, x)
    # Independent reference paths for events and potential controls.
    offsets = np.r_[-1.5, -0.5, 0.0, SHORT, 1.5, 2.0, 2.0 + SHORT, 3.5]
    t = np.arange(n)[:, None] * 6 + offsets
    length = t.shape[1]
    ref = np.zeros_like(t)
    for start in [3, 5 + len(SHORT)]:
        ref[:, start : start + len(SHORT)] = np.cumsum(
            rng.normal(size=d.shape) * noise * np.sqrt(np.diff(np.r_[0.0, SHORT])), axis=1
        )
    # Unbiased rounding of the first restored tick, and a common tick shock on both sides.
    z = np.zeros_like(t)
    z[:, 2] = w
    z[:, 3 : 3 + len(SHORT)] = d
    displacement = np.floor(z + rng.random(z.shape)).astype(int)
    shift = np.rint(ref)
    book = np.empty((n, length, 2, 10, 2))
    level = np.arange(10)
    book[:, :, 0, :, 0] = 1002 + shift[:, :, None] + displacement[:, :, None] + level
    book[:, :, 1, :, 0] = 1000 + shift[:, :, None] - level
    book[:, :, 0, :, 1] = f[(displacement[:, :, None] + level).clip(max=9)]
    book[:, :, 1, :, 1] = f
    v = np.zeros_like(t)
    v[:, 2] = F[w]
    v[np.arange(n), 3 + k] = amount
    trade = (v > 0).astype(int)
    p = np.zeros_like(t)
    p[:, 2] = np.cumsum(f * (1002 + level))[w - 1] / F[w]
    p[np.arange(n), 3 + k] = book[np.arange(n), 2 + k, 0, 0, 0]
    tape = Tape(
        t.ravel(), book.reshape(-1, 2, 10, 2), trade.ravel(), p.ravel(), v.ravel(), np.zeros(t.size, int)
    )
    o, _ = orders(tape)
    select = o["event"] & (o["idx"] % length == 2)
    base, idx, sign, width = (o[key][select] for key in ("pre", "idx", "sign", "d"))
    assert len(idx) == n
    _, response, ctrl = aligned(tape, tape.t[idx], base, sign, width, clock=SHORT, updates=np.array([], int))
    return width[ctrl >= 0], response[ctrl >= 0, :, 0]


def check(inputs):
    rows = []
    for sym, (measured, noise) in inputs.items():
        # Flatten the empirical shape towards a constant to measure power.
        for strength in [0.0, 0.5, 1.0]:
            f = strength * measured + (1 - strength) * measured.mean()
            for model in (1, 2):
                counts = [200, 1000, 4000]
                correct = {n: 0 for n in counts}
                trials = 20
                for trial in range(trials):
                    width, y = simulate(f, model, noise, 4200, 1000 * model + trial)
                    for n in counts:
                        means = np.array([y[:n][width[:n] == d].mean(0) for d in WIDTH])
                        label = identify(f, means)
                        correct[n] += int(label == (model if strength else 0))
                for n in counts:
                    rows.append(
                        dict(
                            symbol=sym,
                            strength=strength,
                            range_elasticity=np.ptp(elasticity(f)),
                            truth=model,
                            expected=model if strength else 0,
                            events=n,
                            trials=trials,
                            correct=correct[n],
                            pass90=int(correct[n] >= 0.9 * trials),
                        )
                    )
            print("Simulated", sym, strength, flush=True)
    return save(rows, "simulation")
