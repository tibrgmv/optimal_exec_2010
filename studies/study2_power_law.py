"""Study 2. Pure power-law books f(x) = q|x|^k (impact D ~ E^delta, delta = 1/(k+1); delta = 1/2 is the square-root law).
Models 1 and 2 coincide after rescaling rho, and the optimal strategy and cost are in closed form.
    python -m studies.study2_power_law
"""
import os
import numpy as np
import pandas as pd
from afs import pure_power, optimal, brute, cost, power_law_closed_form
from afs.style import plt, INK, RED, BLUE, MUTED, save

OUT = "results/study2"
os.makedirs(OUT, exist_ok=True)
X0, q, rho, T, N = 1e5, 5e3, 20, 1, 10
a = np.exp(-rho * T / N)

rows = []
for d in (1, 0.75, 0.5, 0.3):
    S = pure_power(q, 1 / d - 1)
    cf, ratio = power_law_closed_form(X0, N, a, d)
    o1, o2, b = optimal(S, X0, N, a, 1), optimal(S, X0, N, a ** d, 2), brute(S, X0, N, a, 1, 3)
    one = cost(np.r_[X0, np.zeros(N)], S, a, 1)
    rows.append({"delta": d, "first": cf[0], "middle": cf[1], "last": cf[-1], "last/first": cf[-1] / cf[0],
                 "|model 1 - closed form|": np.abs(o1 - cf).max(), "|model 2 (rho*delta) - closed form|": np.abs(o2 - cf).max(),
                 "|numerical optimum - closed form|": np.abs(b - cf).max(),
                 "cost ratio error": cost(cf, S, a, 1) / one - ratio,
                 "model 1 vs 2 cost error": cost(o2, S, a ** d, 2) / cost(o1, S, a, 1) - 1})
t = pd.DataFrame(rows)
t.to_csv(f"{OUT}/closed_form.csv", index=False)
print(t.round(6).T.to_string())

# Continuous-time picture: blocks and cost against rho*T
rT = np.logspace(-1, 2.3, 200)
fig, ax = plt.subplots(1, 2, figsize=(12, 4.4))
for d, c, lab in ((1, INK, "linear, δ = 1 (Obizhaeva-Wang)"), (0.5, RED, "square root, δ = 1/2"), (0.3, BLUE, "δ = 0.3")):
    K = (1 + d) ** (1 / d)
    ax[0].plot(rT, (K - 1) / (rT + K), color=c, label=lab)
    ax[0].plot(rT, 1 / (rT + K), "--", color=c)
    ax[1].plot(rT, (1 + d) / (rT + K) ** d, color=c, label=lab)
    for x in (0.5, 2, 5, 20, 100):                     # discrete check, N = 400
        n = 400
        S, aa = pure_power(1.0, 1 / d - 1), np.exp(-x / n)
        o = optimal(S, 1.0, n, aa, 1)
        ax[1].plot(x, cost(o, S, aa, 1) / cost(np.r_[1.0, np.zeros(n)], S, aa, 1), "o", color=c, ms=5)
ax[0].set(xscale="log", xlabel="ρT  (horizon in units of the volume recovery time)", ylabel="share of the order",
          title="Last block (solid) and first block (dashed)")
ax[1].set(xscale="log", yscale="log", xlabel="ρT", ylabel="cost / cost of a single block trade",
          title="Cost vs one block: formula (lines), Theorem 4.1 (dots)")
ax[0].legend(); ax[1].legend()
save(fig, f"{OUT}/power_law.png")
