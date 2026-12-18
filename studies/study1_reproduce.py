"""Study 1. Do the paper's theorems, corollaries and Figures 3-4 reproduce?
    python -m studies.study1_reproduce
"""
import os
import numpy as np
import pandas as pd
from scipy.optimize import brentq
from afs import power, tabulated, optimal, block, obizhaeva_wang, brute, cost, strategy
from afs.style import plt, INK, RED, GREY, save

OUT = "results/study1"
os.makedirs(OUT, exist_ok=True)
X0, q, rho, T, N = 1e5, 5e3, 20, 1, 10          # the setting of Figure 4
a = np.exp(-rho * T / N)
rows = []
check = lambda name, err, note="": rows.append({"check": name, "max abs error": float(err), "note": note})

# Theorems 4.1 and 5.1 against a numerical minimiser that may also sell
for al in (-2, -1, 0, 0.5, 1):
    for m in (1, 2):
        S = power(q, al)
        check(f"Theorem {'4.1' if m == 1 else '5.1'}, alpha={al}",
              np.abs(optimal(S, X0, N, a, m) - brute(S, X0, N, a, m, 3)).max(), "shares, order size ~1e4")

# Corollary 6.1 / Proposition 6.2 / Corollary 6.4
for lam in (0, 0.5 / q, 0.9 / q):
    check(f"Obizhaeva-Wang recursion vs (27), lambda={lam * q:.1f}/q",
          np.abs(obizhaeva_wang(X0, N, a, q, lam) - block(X0, N, a)).max())

# Remark 7.1: closed form for f = q / sqrt(1 + mu|x|)
mu, m2 = 1.0, 1.0 / (2 * q)
den = m2 * (N ** 2 * (1 - a) ** 2 - (1 + a + a * a))
root = np.sqrt((N + 1 - a * (N - 1)) ** 2 + mu / q * X0 * (N * (1 - a * a) + (1 + a + a * a) * (1 + mu / (4 * q) * X0)))
check("Remark 7.1 closed form", (1 + a + N * (1 - a) * (1 + m2 * X0) - root) / den
      - optimal(tabulated(lambda x: q / np.sqrt(1 + mu * x), 400), X0, N, a, 1)[0])

# Remarks 4.4 and 5.6: continuous-time limit of the initial trade, alpha = 0.5
S, n = power(q, 0.5), 20000
lim1 = brentq(lambda y: S.Finv(X0 - rho * T * y) - S.Finv(y) - y / S.f(S.Finv(y)), 1, X0)
fp = lambda x: -0.5 * q * (1 + x) ** -1.5
lim2 = S.F(brentq(lambda d: S.Finv(X0 - rho * T * d * S.f(d)) - d * (1 + S.f(d) / (S.f(d) + d * fp(d))), 1e-9, 50))
for m, lim in ((1, lim1), (2, lim2)):
    check(f"Remark {'4.4' if m == 1 else '5.6'}: N={n} vs limit", optimal(S, X0, n, np.exp(-rho * T / n), m)[0] - lim,
          f"limit {lim:.1f}")

# Example 5.5: h2 not one-to-one (n = 2, a = 1/2, X0 = N + 9/2)
f55 = lambda x: np.where(x < 0.5, 3.0, np.where(x < 1, 3 - 4 * (x - 0.5), 1.0))
S55, N55 = tabulated(f55, 50, 2_000_001), 6
c55 = {k: cost(s, S55, 0.5, 2) for k, s in (("root 7/2 of (21)", strategy(3.5, 1, N55 + 4.5, N55)),
                                             ("paper's alternative 5/2", strategy(2.5, 1, N55 + 4.5, N55)),
                                             ("numerical optimum", brute(S55, N55 + 4.5, N55, 0.5, 2, 20)))}
for k, v in c55.items():
    rows.append({"check": f"Example 5.5 cost, {k}", "max abs error": np.nan, "note": f"{v:.3f}"})

t = pd.DataFrame(rows)
t.to_csv(f"{OUT}/checks.csv", index=False)
print(t.to_string(index=False))

# Figure 3
x = np.linspace(0, 1, 200)
fig, ax = plt.subplots(figsize=(6, 4))
for al in (-2, -1, 0, 0.5, 1):
    ax.plot(x, power(5000, al).f(x), color=INK)
    ax.text(1.01, power(5000, al).f(1.0), f"α = {al}", va="center", fontsize=10)
ax.set(xlabel="distance from best ask x", ylabel="shares offered f(x)", title="Figure 3: power-law shapes, q = 5000")
save(fig, f"{OUT}/figure3.png")

# Figure 4
als = np.linspace(-2, 1, 121)
o = {m: np.array([optimal(power(q, al), X0, N, a, m) for al in als]) for m in (1, 2)}
fig, ax = plt.subplots(1, 2, figsize=(12, 4.4))
for m, c in ((1, INK), (2, RED)):
    ax[0].plot(als, o[m][:, 0], "--", color=c, label=f"Model {m}: first trade")
    ax[0].plot(als, o[m][:, -1], "-", color=c, label=f"Model {m}: last trade")
    ax[1].plot(als, o[m][:, 1], color=c, label=f"Model {m}")
ax[0].set(xlabel="α", ylabel="shares", title="Figure 4, left: first and last trade")
ax[1].set(xlabel="α", ylabel="shares", title="Figure 4, right: intermediate trades")
ax[0].legend(); ax[1].legend()
save(fig, f"{OUT}/figure4.png")
