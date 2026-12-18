"""Alfonsi, Fruth, Schied (2010): optimal execution in LOBs with general shape functions.

Notation follows the paper: f shape, F its antiderivative, Ft = \\tilde F = int x f(x) dx,
a = exp(-rho*tau), model 1 = volume E recovers, model 2 = extra spread D recovers.
"""
from dataclasses import dataclass
from typing import Callable
import numpy as np
from scipy.integrate import cumulative_trapezoid
from scipy.optimize import brentq, minimize


@dataclass
class Shape:
    f: Callable
    F: Callable
    Finv: Callable
    Ft: Callable


def odd(g):
    return lambda x: np.sign(x) * g(np.abs(x))


def power(q, al):
    """Eq. (34): f(x) = q / (|x|+1)^al, closed forms (al <= 1 keeps F unbounded)."""
    if al == 1:
        F, Fi = lambda x: q * np.log1p(x), lambda y: np.expm1(y / q)
        Ft = lambda x: q * (x - np.log1p(x))
    else:
        b = 1 - al
        F = lambda x: q / b * ((1 + x) ** b - 1)
        Fi = lambda y: (1 + b * y / q) ** (1 / b) - 1
        Ft = lambda x: q * (((1 + x) ** (b + 1) - 1) / (b + 1) - ((1 + x) ** b - 1) / b)
    return Shape(lambda x: q * (np.abs(x) + 1) ** -al, odd(F), odd(Fi), lambda x: Ft(np.abs(x)))


def pure_power(q, k):
    """f(x) = q|x|^k, i.e. price impact D = c E^delta with delta = 1/(k+1). k=1 is the square-root law."""
    return Shape(lambda x: q * np.abs(x) ** k,
                 odd(lambda x: q * x ** (k + 1) / (k + 1)),
                 odd(lambda y: ((k + 1) * y / q) ** (1 / (k + 1))),
                 lambda x: q * np.abs(x) ** (k + 2) / (k + 2))


def tabulated(f, xmax, n=400_001):
    """Any symmetric shape given on x >= 0, integrated on a grid."""
    x = np.linspace(0, xmax, n)
    F, Ft = cumulative_trapezoid(f(x), x, initial=0), cumulative_trapezoid(x * f(x), x, initial=0)
    return Shape(lambda z: f(np.abs(z)), odd(lambda z: np.interp(z, x, F)),
                 odd(lambda y: np.interp(y, F, x)), lambda z: np.interp(np.abs(z), x, Ft))


def cost(xi, S, a, model):
    """Impact cost C^(i)(xi) of eq. (43) in the collapsed-spread model (35)-(37); excludes A0*X0."""
    D = c = 0.0
    for x in xi:
        D1 = S.Finv(x + S.F(D))
        c += S.Ft(D1) - S.Ft(D)
        D = S.Finv(a * S.F(D1)) if model == 1 else a * D1
    return float(c)


def strategy(x0, mid, X0, N):
    return np.r_[x0, np.full(N - 1, mid), X0 - x0 - (N - 1) * mid]


def optimal(S, X0, N, a, model):
    """Theorem 4.1 (model 1) / Theorem 5.1 (model 2)."""
    if model == 1:
        h1 = lambda y: S.Finv(y) - a * S.Finv(a * y)
        x0 = brentq(lambda y: S.Finv(X0 - N * y * (1 - a)) - h1(y) / (1 - a), 0, X0 / (N * (1 - a)))
        return strategy(x0, x0 * (1 - a), X0, N)
    h2 = lambda d: d * (S.f(d) - a * a * S.f(a * d)) / (S.f(d) - a * S.f(a * d))
    d0 = brentq(lambda d: S.Finv(X0 - N * (S.F(d) - S.F(a * d))) - h2(d), 1e-12, S.Finv(X0))
    return strategy(S.F(d0), S.F(d0) - S.F(a * d0), X0, N)


def block(X0, N, a):
    """Corollary 6.1: block-shaped LOB (Obizhaeva-Wang), independent of q and of permanent impact."""
    x0 = X0 / ((N - 1) * (1 - a) + 2)
    return strategy(x0, x0 * (1 - a), X0, N)


def obizhaeva_wang(X0, N, a, q, lam=0.0):
    """Proposition 6.2: recursive scheme (31)-(33) with permanent impact lam."""
    k = 1 / q - lam
    al, be, ga, coef = 1 / (2 * q) - lam, 1.0, 0.0, {}
    for n in range(N, 0, -1):
        de = 1 / (1 / (2 * q) + al - be * k * a + ga * k * k * a * a)
        ep, ph = lam + 2 * al - be * k * a, 1 - be * a + 2 * ga * k * a * a
        coef[n] = de, ep, ph
        al, be, ga = al - de * ep ** 2 / 4, be * a + de * ep * ph / 2, ga * a * a - de * ph ** 2 / 4
    xi, X, D = [], X0, 0.0  # D is the temporary part kappa * sum a^(n-k) xi_k only, see README
    for n in range(N):
        de, ep, ph = coef[n + 1]
        x = de * (ep * X - ph * D) / 2
        xi.append(x)
        X, D = X - x, a * (D + k * x)
    return np.array(xi + [X])


def brute(S, X0, N, a, model, starts=6, seed=0):
    """Unconstrained-sign numerical minimiser over {sum xi = X0}; independent check of the theorems."""
    rng, best = np.random.default_rng(seed), None
    for _ in range(starts):
        r = minimize(lambda z: cost(X0 * np.r_[z, 1 - z.sum()], S, a, model) / X0,
                     rng.dirichlet(np.ones(N + 1))[:N], method="BFGS", options={"gtol": 1e-9})
        best = r if best is None or r.fun < best.fun else best
    return X0 * np.r_[best.x, 1 - best.x.sum()]


def power_law_closed_form(X0, N, a, delta):
    """Study 2: f(x) = q|x|^k, delta = 1/(k+1). Returns the strategy and cost / (cost of one block trade)."""
    kap = ((1 - a ** (1 + delta)) / (1 - a)) ** (1 / delta)
    x0 = X0 / (N * (1 - a) + kap)
    return strategy(x0, x0 * (1 - a), X0, N), (kap / (N * (1 - a) + kap)) ** delta
