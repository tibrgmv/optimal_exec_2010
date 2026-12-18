"""python tests/test_afs.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from afs import power, pure_power, optimal, block, obizhaeva_wang, brute, cost, power_law_closed_form

X0, q, N, a = 1e5, 5e3, 10, np.exp(-2)
for m in (1, 2):                                    # block book: both theorems reduce to Corollary 6.1
    assert np.allclose(optimal(power(q, 0), X0, N, a, m), block(X0, N, a))
    for al in (-1, 0.5):                            # theorems = numerical optimum, all orders are buys
        o = optimal(power(q, al), X0, N, a, m)
        assert np.allclose(o, brute(power(q, al), X0, N, a, m, 2), atol=0.1) and o.min() > 0 and np.isclose(o.sum(), X0)
assert np.allclose(obizhaeva_wang(X0, N, a, q, 0.5 / q), block(X0, N, a))
cf, ratio = power_law_closed_form(X0, N, a, 0.5)    # square-root book
S = pure_power(q, 1)
assert np.allclose(cf, optimal(S, X0, N, a, 1)) and np.allclose(cf, optimal(S, X0, N, a ** 0.5, 2))
assert np.isclose(cost(cf, S, a, 1) / cost(np.r_[X0, np.zeros(N)], S, a, 1), ratio)
print("ok")
