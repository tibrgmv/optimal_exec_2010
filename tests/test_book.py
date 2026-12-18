"""Small deterministic tests without market data."""

import unittest
import numpy as np
from afs.book import Tape, walk, orders, response, band, refill, match
from studies.moex_sim import identify, simulate, WIDTH, path
from studies.moex_cost import predict
from afs import power


def fixture(sign=1):
    b = np.empty((6, 2, 10, 2), dtype=int)
    b[:, 0, :, 0] = 101 + np.arange(10)
    b[:, 1, :, 0] = 99 - np.arange(10)
    b[:, :, :, 1] = 10
    b[1:3, 0, :, 0] += 2
    b[3:, 0, 0, 1] = 4
    if sign < 0:
        b = b[:, ::-1].copy()
        b[:, :, :, 0] = 200 - b[:, :, :, 0]
    return Tape(
        np.array([0.0, 1.0, 1.0, 1.005, 1.1, 3.0]),
        b,
        np.array([0, 1, 1, 0, 0, 0]) * sign,
        np.array([0, 100 + sign, 100 + 2 * sign, 0, 0, 0]),
        np.array([0, 10, 10, 0, 0, 0]),
        np.zeros(6, int),
    )


class TestBook(unittest.TestCase):
    def test_walk(self):
        lvl = fixture().book[:1, 0]
        n, p, px, fill = walk(lvl, np.array([20]))
        self.assertEqual((n[0], p[0], px[0]), (2, 103, 101.5))
        self.assertEqual(fill.sum(), 20)
        self.assertEqual(walk(lvl, np.array([100]))[0][0], 10)
        self.assertTrue(np.isnan(band(lvl, np.array([101]), np.array([11]), np.array([1]))[0]))

    def test_group_alignment_and_symmetry(self):
        for s in [1, -1]:
            tape = fixture(s)
            o, a = orders(tape)
            self.assertEqual((a["correct"], a["unexplained"], a["orders"]), (1, 0, 1))
            self.assertEqual(o["levels"][0], 2)
            self.assertTrue((tape.spread > 0).all())
            self.assertEqual(o["idx"][0], 2)
            y = response(tape, np.array([1.0]), o["pre"], o["sign"], o["d"])
            np.testing.assert_equal(y[0, 0], [2.0, 0.0, 20.0, 20.0])
            np.testing.assert_equal(y[0, 2], [0.0, 0.0, 6.0, 6.0])
            self.assertTrue(np.isnan(y[0, 8]).all())
            flow = refill(
                tape.t,
                tape.book,
                tape.side,
                tape.size,
                tape.segment,
                o["idx"],
                np.array([1.0]),
                o["sign"],
                o["d"],
            )
            self.assertEqual(flow[0, 0, 0], 14)
            tape.segment[3:] = 1
            self.assertTrue(
                np.isnan(response(tape, np.array([1.0]), o["pre"], o["sign"], o["d"])[0, 2]).all()
            )

    def test_half_second_anchor(self):
        t = np.arange(0.0, 2001.0, 0.5)
        b = np.repeat(fixture().book[:1], len(t), axis=0)
        zero = np.zeros(len(t), dtype=int)
        tape = Tape(t, b, zero, zero, zero, zero)
        chosen = match(tape, np.array([1000.5]), np.array([2001]), np.array([1]))
        self.assertEqual(chosen[0], 415.5)

    def test_no_controls(self):
        self.assertEqual(match(fixture(), np.array([1.0]), np.array([0]), np.array([1]))[0], -1)

    def test_volume_discrepancy(self):
        tape = fixture()
        tape.size[1] += 5
        self.assertEqual(orders(tape)[1]["unexplained"], 5)

    def test_simulation(self):
        f = np.array([50, 28, 15, 12, 10, 10, 8, 7, 6, 6])
        for model in (1, 2):
            w, y = simulate(f, model, 1, 2000, 777)
            mu = np.array([y[w == d].mean(0) for d in WIDTH])
            self.assertEqual(identify(f, mu), model)
            pure = np.diff(np.arange(11, dtype=float) ** 1.4)
            self.assertEqual(identify(pure, path(pure, model, WIDTH, 0.25)), 0)

    def test_run_cost(self):
        z = dict(
            count=np.array([3]),
            qty=np.ones(3),
            dt=np.zeros(3),
            paid=np.ones(3) * 2.5,
            half=np.ones(1),
            mid=np.array([1000.0]),
        )
        for model in ["M1", "M2", "OW"]:
            err, _ = predict(z, power(1, 0), {("D", "exp"): [2], ("E", "exp"): [2]}, model)
            np.testing.assert_allclose(err, 0, atol=1e-10)


if __name__ == "__main__":
    unittest.main()
