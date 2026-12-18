"""Forecast invariants and independent recomputation from the saved day totals."""

import unittest
from types import SimpleNamespace
import numpy as np
import pandas as pd
from afs.book import Tape
from afs.execution import FEATURES, quote, state, extract_runs, CORE, TRANSFER
from studies.execution_cost import DEST, jobs, draws


def snapshot():
    b = np.zeros((2, 10, 2))
    b[0, :, 0] = 101 + 2 * np.arange(10)
    b[1, :, 0] = 99 - 2 * np.arange(10)
    b[:, :, 1] = 10
    return b


class Fixed:
    feature_names_ = FEATURES

    def __init__(self, value):
        self.value = value

    def predict(self, x, thread_count):
        assert list(x.columns) == FEATURES
        return np.full(len(x), self.value)


class ForecastTest(unittest.TestCase):
    def test_walk_and_bounds(self):
        b = snapshot()
        self.assertEqual(quote(Fixed(0), b, 1, 10)["vwap_ticks"], 101)
        self.assertEqual(quote(Fixed(0), b, 1, 20)["vwap_ticks"], 102)
        self.assertEqual(quote(Fixed(0.25), b, 1, 20)["vwap_ticks"], 101.5)
        self.assertEqual(quote(Fixed(0.25), b, -1, 20)["vwap_ticks"], 98.5)
        self.assertEqual(quote(Fixed(10), b, 1, 20)["vwap_ticks"], 101)
        self.assertEqual(quote(Fixed(-10), b, 1, 20)["vwap_ticks"], 102)
        self.assertEqual(quote(Fixed(0), b, 1, 100)["vwap_ticks"], 110)
        for qty in [0, -5, 101]:
            with self.assertRaises(ValueError):
                quote(Fixed(0), b, 1, qty)
        b[0, 0, 0] = 99
        with self.assertRaises(ValueError):
            quote(Fixed(0), b, 1, 5)

    def test_snapshot_only(self):
        b = np.repeat(snapshot()[None], 4, axis=0)
        t = Tape(
            np.arange(4, dtype=float) * 0.4,
            b,
            np.array([0, 1, 1, 1]),
            np.array([0, 101, 103, 105]),
            np.array([0, 10, 10, 10]),
            np.zeros(4, int),
        )
        a, _ = extract_runs(t)
        self.assertEqual(len(a), 1)
        self.assertEqual(a.walk.iloc[0], 2)
        self.assertEqual(a.label.iloc[0], 2)
        # Keep parent side and quantity, change every child field and all later books.
        t.price[1:] = [102, 104, 108]
        t.book[1:, :, :, 0] += 10
        t.size[1:] = [5, 5, 20]
        t.t[1:] = [0.7, 1.0, 1.1]
        c, _ = extract_runs(t)
        self.assertNotEqual(c.label.iloc[0], a.label.iloc[0])
        pd.testing.assert_frame_equal(a[FEATURES], c[FEATURES])

    def test_units_and_side(self):
        b = np.stack([snapshot()] * 3)
        b[1, :, :, 0] += 120
        b[1, :, :, 1] *= 5
        a = state(SimpleNamespace(book=b), np.arange(3), np.array([1, 1, -1]), np.array([27, 135, 27]))
        np.testing.assert_allclose(a[FEATURES].values, np.repeat(a[FEATURES].values[:1], 3, axis=0))

    def test_partitions(self):
        dates = [{d for _, d in jobs(k)} for k in ("fit", "validation", "test")]
        self.assertEqual(list(map(len, dates)), [40, 20, 23])
        self.assertTrue(max(dates[0]) < min(dates[1]) <= max(dates[1]) < min(dates[2]))
        self.assertFalse(set(TRANSFER) & set(CORE))
        for block in (1, 3):
            self.assertTrue((draws(23, block).sum(1) == 23).all())

    def test_results(self):
        d = pd.read_csv(DEST / "test_days.csv")
        s = pd.read_csv(DEST / "test_scores.csv")
        a = pd.read_csv(DEST / "coverage_test.csv")
        self.assertEqual(len(d), 23 * 5)
        self.assertEqual(int(d.n.sum()), int(a.runs.sum()))
        self.assertFalse(d.duplicated(["symbol", "date"]).any())
        for stocks, name in [(CORE, "core"), (TRANSFER, "transfer")]:
            t = d[d.symbol.isin(stocks)].groupby("symbol").sum(numeric_only=True)
            out = s.query("sample=='all' and symbol==@name and block==1").set_index("weight")
            self.assertAlmostEqual(
                out.loc["equal_stock", "gain_vs_static"], 100 * (1 - t.corrected / t.static).mean(), places=6
            )
            self.assertAlmostEqual(
                out.loc["pooled", "gain_vs_static"], 100 * (1 - t.corrected.sum() / t.static.sum()), places=6
            )
            self.assertAlmostEqual(out.loc["pooled", "corrected"], t.corrected.sum() / t.n.sum(), places=7)
        z = s.query("sample=='within_best'")
        np.testing.assert_allclose(z.static, z.corrected)
        ref = pd.read_csv(DEST / "reference.csv")
        reference = ref.query("symbol=='pooled' and benchmark=='static'").iloc[0]
        self.assertAlmostEqual(
            reference.corrected_bp,
            s.query("symbol=='core' and sample=='all' and weight=='pooled' and block==1").corrected.iloc[0],
            places=7,
        )
