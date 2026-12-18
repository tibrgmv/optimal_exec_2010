"""Study 3. How robust is "robust"? Cost of trading the wrong schedule vs cost of forecasting with the wrong model.
    python -m studies.study3_robustness
"""
import os
import numpy as np
import pandas as pd
from afs import power, pure_power, optimal, block, cost
from afs.style import plt, INK, RED, BLUE, save

OUT = "results/study3"
os.makedirs(OUT, exist_ok=True)
X0, q, rho, T, N = 1e5, 5e3, 20, 1, 10
a = np.exp(-rho * T / N)

# (a) The paper's setting: excess cost in % of the optimal impact cost
rows = []
for name, S in [(f"alpha={al}", power(q, al)) for al in (-2, -1, 0, 0.5, 1)] + [("square root", pure_power(q, 1))]:
    for m in (1, 2):
        c0 = cost(optimal(S, X0, N, a, m), S, a, m)
        ex = lambda x: 100 * (cost(x, S, a, m) / c0 - 1)
        rows.append({"book": name, "model": m, "optimal cost per share": c0 / X0,
                     "block-book schedule (27)": ex(block(X0, N, a)), "equal trades": ex(np.full(N + 1, X0 / (N + 1))),
                     "other model's optimum": ex(optimal(S, X0, N, a, 3 - m)),
                     "rho halved": ex(optimal(S, X0, N, a ** 0.5, m)), "rho doubled": ex(optimal(S, X0, N, a ** 2, m))})
t = pd.DataFrame(rows)
t.to_csv(f"{OUT}/paper_setting.csv", index=False)
print(t.round(3).to_string(index=False))

# (b) Near-continuous trading (N = 200), power-law books: what is the optimal schedule worth?
rTs, n, rows = np.logspace(-1, 2, 25), 200, []
for d in (1, 0.5, 0.3):
    S = pure_power(1.0, 1 / d - 1)
    for x in rTs:
        aa = np.exp(-x / n)
        c0 = cost(optimal(S, 1.0, n, aa, 1), S, aa, 1)
        ex = lambda s: 100 * (cost(s, S, aa, 1) / c0 - 1)
        rows.append({"delta": d, "rhoT": x, "twap": ex(np.full(n + 1, 1 / (n + 1))), "block_schedule": ex(block(1.0, n, aa)),
                     "rho_x2": ex(optimal(S, 1.0, n, aa ** 2, 1)), "rho_half": ex(optimal(S, 1.0, n, aa ** 0.5, 1))})
g = pd.DataFrame(rows)
g.to_csv(f"{OUT}/schedule_value.csv", index=False)
print(g.groupby("delta")[["twap", "block_schedule", "rho_x2", "rho_half"]].max().round(2))

fig, ax = plt.subplots(1, 2, figsize=(13, 4.4))
for d, c, lab in ((1, INK, "linear, δ = 1"), (0.5, RED, "square root, δ = 1/2"), (0.3, BLUE, "δ = 0.3")):
    s = g[g.delta == d]
    ax[0].plot(s.rhoT, s.twap, color=c, label=lab)
    ax[0].plot(s.rhoT, s.block_schedule, ":", color=c)
al = np.linspace(-2, 1, 61)
for m, c in ((1, INK), (2, RED)):
    ax[1].plot(al, [cost(optimal(power(q, x), X0, N, a, m), power(q, x), a, m) / X0 for x in al], color=c, label=f"Model {m}")
ax[0].set(xscale="log", xlabel="ρT", ylabel="extra cost, % of optimal",
          title="Wrong schedule: TWAP (solid), block-book rule (dotted)")
ax[1].set(yscale="log", xlabel="shape exponent α (the paper's Figure 4 setting)", ylabel="impact cost per share",
          title="Wrong model: the cost forecast")
ax[1].set_yticks([0.5, 1, 2, 4, 8], labels=["0.5", "1", "2", "4", "8"]); ax[1].minorticks_off()
ax[0].legend(loc="upper right", fontsize=10); ax[1].legend()
save(fig, f"{OUT}/robustness.png")
