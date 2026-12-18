"""Aggregate figures only."""

import numpy as np
import pandas as pd
from afs.book import OUT, SYMS
from afs.style import plt, save, BLUE, GREY, RED, INK


def plot():
    curves = pd.read_csv(OUT / "curves.csv")
    curves = curves.query("split=='holdout' and scale=='seconds'")
    profiles = pd.read_csv(OUT / "shape.csv").query("side=='both' and split=='train'")
    fig, axes = plt.subplots(2, 3, figsize=(14, 7), sharex="row")
    for j, sym in enumerate(SYMS):
        p = profiles[profiles.symbol == sym]
        ax = axes[0, j]
        ax.set_title(sym, fontweight="bold")
        ax.bar(p.tick, p.density, color=BLUE, width=0.75)
        ax.vlines(p.tick, p.density_lo, p.density_hi, color=INK, lw=1.4)
        ax.set_xticks([0, 2, 4, 6, 8])
        ax = axes[1, j]
        ax.axhline(1, color=GREY, ls="--", lw=1)
        ax.plot(p.tick, p.elasticity, "o-", color=RED, ms=4)
        ax.fill_between(p.tick, p.elasticity_lo, p.elasticity_hi, color=RED, alpha=0.12)
        ax.set_xlabel("Depth in ticks")
        ax.set_xticks([1, 3, 5, 7, 9])
    axes[0, 0].set_ylabel("Lots per tick")
    axes[1, 0].set_ylabel("Elasticity of cumulative depth")
    fig.suptitle("Displayed liquidity on training days", x=0.05, ha="left", fontweight="bold", size=17)
    fig.tight_layout(pad=1.4)
    save(fig, OUT / "shape.png")

    def axis(ax):
        ax.set_xscale("log")
        ax.set_xticks([0.001, 0.1, 1, 10, 60, 1800], ["1 ms", "0.1 s", "1 s", "10 s", "1 m", "30 m"])
        ax.tick_params(labelsize=9)
        ax.axhline(0, color=GREY, ls="--", lw=1)

    def line(ax, d, k, label, col):
        d = d[d.n >= 200]
        ax.plot(d.horizon, d[k], color=col, label=label)
        ax.fill_between(d.horizon, d[k + "_lo"], d[k + "_hi"], color=col, alpha=0.10)

    fig, axes = plt.subplots(2, 3, figsize=(15, 7))
    for j, sym in enumerate(SYMS):
        c = curves[curves.symbol == sym]
        ax = axes[0, j]
        ax.set_title(sym, fontweight="bold")
        axis(ax)
        line(ax, c[c.group == "all"], "hit", "Hit side", RED)
        line(ax, c[c.group == "all"], "opposite", "Opposite side", BLUE)
        line(ax, c[c.group == "placebo"], "hit", "Shifted event", GREY)
        ax = axes[1, j]
        axis(ax)
        for k, name, color in [
            ("D", "Displacement", RED),
            ("E", "Fixed band", BLUE),
            ("moving", "Moving band", GREY),
        ]:
            line(ax, c[c.group == "all"], k, name, color)
    axes[0, 0].set_ylabel("Quote change (ticks)")
    axes[1, 0].set_ylabel("Fraction remaining")
    for i in [0, 1]:
        axes[i, 1].legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=3)
    fig.suptitle(
        "After a sweep  /  held-out days, matched differences and 95% intervals",
        x=0.05,
        ha="left",
        fontweight="bold",
        size=16,
    )
    fig.tight_layout(pad=1.2)
    save(fig, OUT / "recovery.png")

    fig, axes = plt.subplots(2, 3, figsize=(15, 7))
    for j, sym in enumerate(SYMS):
        c = curves[curves.symbol == sym]
        axes[0, j].set_title(sym, fontweight="bold")
        for i, k in enumerate(["D", "E"]):
            ax = axes[i, j]
            axis(ax)
            for g, col, label in [
                ("q1", BLUE, "1 to <1.5×"),
                ("q2", GREY, "1.5 to <3×"),
                ("q3", RED, "3× or more"),
            ]:
                line(ax, c[c.group == g], k, label, col)
    axes[0, 0].set_ylabel("Displacement remaining")
    axes[1, 0].set_ylabel("Fixed-band deficit remaining")
    axes[1, 1].legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=3)
    fig.suptitle(
        "Recovery by order size relative to the best queue  /  held-out days",
        x=0.05,
        ha="left",
        fontweight="bold",
        size=16,
    )
    fig.tight_layout(pad=1.2)
    save(fig, OUT / "sizes.png")
