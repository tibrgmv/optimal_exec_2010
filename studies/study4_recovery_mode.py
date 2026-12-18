"""Study 4. Which recovery mode do public crypto trades support: volume (Model 1) or price (Model 2)?
    python -m studies.study4_recovery_mode fit BTCUSDT     # 1 min per symbol; also ETHUSDT, SOLUSDT
    python -m studies.study4_recovery_mode table
    python -m studies.study4_recovery_mode timescales BTCUSDT   # 1 min per symbol, then: timescales-table
    python -m studies.study4_recovery_mode plot
"""
import itertools
import os, sys
import numpy as np
import pandas as pd
from afs.data import load, SYMBOLS
from afs.impact import GRID, HORIZONS, HALF, sufficient_stats, gram_stats

OUT = "results/study4"
os.makedirs(OUT, exist_ok=True)
c, e0, half, mode = GRID.T
FAMILIES = {"linear (Obizhaeva-Wang)": c == 1, "pure power law": e0 == 1e-9,
            "crossover, Model 1": mode == 1, "crossover, Model 2": mode == 2}
LABEL = ("10 s", "1 min", "5 min", "30 min")


def evaluate(sxy, sxx, syy):
    """Six blocks of ten days: choose parameters and scale on five blocks, score on the sixth."""
    D, rows, daily = len(syy), [], {}
    folds = [(np.arange(D) // 10 != k, np.arange(D) // 10 == k) for k in range(6)]
    for j, lab in enumerate(LABEL):
        for fam, mask in FAMILIES.items():
            sse, pick = np.zeros(D), []
            for tr, te in folds:
                xy, xx = sxy[tr][:, mask, j].sum(0), sxx[tr][:, mask, j].sum(0)
                g = np.flatnonzero(mask)[np.argmax(xy ** 2 / xx)]
                lam = sxy[tr, g, j].sum() / sxx[tr, g, j].sum()
                sse[te] = syy[te, j] - 2 * lam * sxy[te, g, j] + lam ** 2 * sxx[te, g, j]
                pick.append(GRID[g])
            daily[lab, fam] = sse / syy[:, j]
            med = np.median(pick, axis=0)                 # typical choice over the six folds
            xy, xx = sxy[:, mask, j].sum(0), sxx[:, mask, j].sum(0)
            rows.append({"horizon": lab, "family": fam, "R2 out of sample, %": 100 * (1 - sse.sum() / syy[:, j].sum()),
                         "R2 in sample, %": 100 * (xy ** 2 / xx).max() / syy[:, j].sum(),
                         "c": f"{med[0]:g}", "E0": f"{med[1]:g}", "half-life, s": f"{med[2]:g}"})
        d = 100 * (daily[lab, "crossover, Model 1"] - daily[lab, "crossover, Model 2"])     # > 0: Model 2 fits better
        rows.append({"horizon": lab, "family": "Model 2 minus Model 1, per day", "R2 out of sample, %": d.mean(),
                     "c": f"t = {d.mean() / d.std(ddof=1) * np.sqrt(D):.1f}", "E0": f"better on {int((d > 0).sum())}/{D} days",
                     "se": d.std(ddof=1) / np.sqrt(D)})
    return pd.DataFrame(rows)


CS = (0.5, 0.6, 0.7, 0.8, 1.0)                           # pure power laws, Model 1 (= Model 2 at another rate)
TGRID = np.array([(cc, 1e-9, h, 1) for cc in CS for h in HALF])


def timescales(sxy, sxx, syy):
    """One parameter set for all four horizons at once (each horizon weighted by 1 / its variance), six-fold CV."""
    D, n, rows = len(syy), len(HALF), []
    folds = [(np.arange(D) // 10 != k, np.arange(D) // 10 == k) for k in range(6)]
    sets = {"linear, one time scale": [(i,) for i in range(4 * n, 5 * n)],
            "power law, one time scale": [(i,) for i in range(4 * n)],
            "power law, two time scales": [(k * n + i, k * n + j) for k in range(4) for i, j in itertools.combinations(range(n), 2)]}
    for fam, cands in sets.items():
        sse, pick = np.zeros((D, len(LABEL))), []
        for tr, te in folds:
            w = 1 / syy[tr].sum(0)
            A, b = np.einsum("h,hij->ij", w, sxx[tr].sum(0)), w @ sxy[tr].sum(0)
            best = (-np.inf, None, None)
            for S in cands:
                S = list(S)
                beta = np.linalg.solve(A[np.ix_(S, S)], b[S])
                if (beta > 0).all() and beta @ b[S] > best[0]:
                    best = (beta @ b[S], S, beta)
            _, S, beta = best
            sse[te] = syy[te] - 2 * sxy[te][:, :, S] @ beta + np.einsum("i,dhij,j->dh", beta, sxx[te][:, :, S][:, :, :, S], beta)
            pick.append(sorted(TGRID[S, 2]) + [TGRID[S[0], 0]])
        med = np.median(pick, axis=0)
        rows.append({"family": fam, **{l: 100 * (1 - sse[:, j].sum() / syy[:, j].sum()) for j, l in enumerate(LABEL)},
                     "c": med[-1], "half-lives, s": " + ".join(f"{x:g}" for x in med[:-1])})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    if sys.argv[1] == "timescales":
        sxy, sxx, syy = gram_stats(*load(sys.argv[2]), TGRID)
        np.savez_compressed(f"{OUT}/{sys.argv[2]}_gram.npz", sxy=sxy, sxx=sxx.astype("f4"), syy=syy)
    elif sys.argv[1] == "timescales-table":
        for s in SYMBOLS:
            z = np.load(f"{OUT}/{s}_gram.npz")
            t = timescales(z["sxy"], z["sxx"].astype(float), z["syy"])
            t.insert(0, "symbol", s)
            t.to_csv(f"{OUT}/{s}_timescales.csv", index=False)
            print(t.round(1).to_string(index=False), "\n")
    elif sys.argv[1] == "plot":
        from afs.style import plt, INK, RED, BLUE, MUTED, save
        fig, ax = plt.subplots(1, 2, figsize=(13, 4.4))
        for k, (s, col) in enumerate(zip(SYMBOLS, (INK, RED, BLUE))):
            t = pd.read_csv(f"{OUT}/{s}.csv")
            d = t[t.family.str.startswith("Model 2 minus")].reset_index()
            ok = d.se < 1                                  # ETH at 5 and 30 min is unstable out of sample, see README
            ax[0].errorbar(np.arange(4)[ok] + 0.12 * (k - 1), d["R2 out of sample, %"][ok], 2 * d.se[ok], fmt="o", color=col,
                           capsize=3, label=s[:3])
            hl = t[t.family == "pure power law"]["half-life, s"].astype(float)
            ax[1].plot([10, 60, 300, 1800], hl, "o-", color=col, label=s[:3])
        ax[0].axhline(0, color=MUTED, lw=1)
        ax[0].set_xticks(range(4), LABEL)
        ax[0].set(xlabel="horizon of the price change", ylabel="R² points, mean over days ± 2 s.e.", ylim=(-2.6, 2.6),
                  title="Model 2 minus Model 1, out of sample")
        ax[0].text(0.02, 0.95, "above zero: price recovery fits better\nfor scale: power law beats linear by 6–9 points at 10 s",
                   transform=ax[0].transAxes, va="top", fontsize=10, color=MUTED)
        ax[1].plot([10, 1800], [30, 5400], ":", color=MUTED, lw=1)
        ax[1].text(150, 170, "half-life = 3 × horizon", color=MUTED, fontsize=10, rotation=31)
        ax[1].set(xscale="log", yscale="log", xlabel="horizon of the price change, s", ylabel="fitted half-life, s",
                  title="The fitted recovery time follows the horizon")
        ax[0].legend(loc="lower left", ncol=3); ax[1].legend()
        save(fig, f"{OUT}/recovery_mode.png")
    elif sys.argv[1] == "fit":
        sxy, sxx, syy = sufficient_stats(*load(sys.argv[2]))
        np.savez_compressed(f"{OUT}/{sys.argv[2]}.npz", sxy=sxy.astype("f4"), sxx=sxx.astype("f4"), syy=syy)
    else:
        for s in SYMBOLS:
            z = np.load(f"{OUT}/{s}.npz")
            t = evaluate(z["sxy"].astype(float), z["sxx"].astype(float), z["syy"])
            t.insert(0, "symbol", s)
            t.to_csv(f"{OUT}/{s}.csv", index=False)
            print(t.round(2).fillna("").to_string(index=False), "\n")
            # in sample: the pure power law that is best at one horizon (rows), scored at every horizon (columns)
            r2 = z["sxy"].astype(float).sum(0) ** 2 / z["sxx"].astype(float).sum(0) / z["syy"].sum(0)
            m = np.flatnonzero(e0 == 1e-9)
            tr = pd.DataFrame(100 * r2[m[r2[m].argmax(0)]], index=[f"fitted at {l}" for l in LABEL], columns=LABEL)
            tr.to_csv(f"{OUT}/{s}_transfer.csv")
            print(tr.round(1), "\n")
