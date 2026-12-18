"""Integrity checks for the published aggregate tables. No local raw data required."""

import unittest
from pathlib import Path
import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parents[1] / "results/study5"


class TestOutputs(unittest.TestCase):
    def test_calendar(self):
        d = pd.read_csv(OUT / "days.csv")
        calendar = pd.read_csv(OUT.parents[1] / "studies/study5_days.csv").set_index("date")
        self.assertEqual(len(d), 180)
        for _, days in d.groupby("symbol"):
            self.assertEqual(days.day.tolist(), calendar.index.tolist())
            self.assertEqual(days.split.tolist(), calendar.split.tolist())
        self.assertTrue((d.matched <= d.events).all())
        self.assertTrue((d.min_control_lag_s >= 60).all())
        self.assertTrue((d.max_control_lag_s <= 900).all())
        self.assertTrue((d.crossed <= d.invalid).all())
        if (OUT / "source.csv").is_file():
            source = pd.read_csv(OUT / "source.csv")
            self.assertEqual(source.crossed.sum(), 0)
            self.assertEqual(source.raw_nonpositive_spread.sum(), d.crossed.sum())

    def test_pairs(self):
        d = pd.read_csv(OUT / "curves.csv")
        np.testing.assert_allclose(d.mid, (d.hit + d.opposite) / 2, atol=1e-6, equal_nan=True)
        for key in ["D", "E", "moving"]:
            np.testing.assert_allclose(d[key + "_recovered"], 1 - d[key], atol=1e-5, equal_nan=True)
        self.assertTrue((d.n >= d.n_E).all())
        self.assertTrue((d.n >= d.n_moving).all())

    def test_scores(self):
        d = pd.read_csv(OUT / "run_cost.csv")
        for _, stock in d.groupby("symbol"):
            self.assertEqual(stock.runs.nunique(), 1)
            base = stock.loc[stock.model == "static", "mae_bp"].item()
            np.testing.assert_allclose(stock.mae_bp - base, stock.vs_static_bp, rtol=1e-5)
        sim = pd.read_csv(OUT / "simulation.csv")
        null = sim[sim.strength == 0]
        self.assertTrue((null.expected == 0).all())
        self.assertTrue((null.correct == null.trials).all())
