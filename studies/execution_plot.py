"""Compare the locked primary test with controls and transfer checks."""

import pandas as pd
from afs.style import plt, save, BLUE, GREY, RED
from studies.execution_cost import DEST


def plot():
    df = pd.read_csv(DEST / "test_scores.csv")
    main = df.query("sample=='all' and block==1")
    fig, axes = plt.subplots(1, 2, figsize=(12.6, 4.7))

    def row(ax, i, label, v, col):
        lo, hi = v.gain_vs_static_lo, v.gain_vs_static_hi
        ax.hlines(i, lo, hi, color=col, lw=2.2)
        ax.plot(v.gain_vs_static, i, "o", color=col, ms=7)
        value = f"{v.gain_vs_static:.2f}%" if abs(v.gain_vs_static) < 0.05 else f"{v.gain_vs_static:.1f}%"
        ax.text(hi + 0.9, i, value, va="center", color=col, fontsize=10)
        ax.text(-0.04, i, label, transform=ax.get_yaxis_transform(), ha="right", va="center", fontsize=11)

    for ax in axes:
        ax.grid(axis="y", visible=False)
        ax.axvline(0, color=GREY, ls="--", lw=1)
        ax.set_yticks([])
        ax.set_ylim(-0.6, 4.6)
        ax.set_xlabel("Reduction in mean absolute error (%)")
    for i, sym in enumerate(["YDEX", "SFIN", "GEMC", "MTSS", "BANE"]):
        row(axes[0], 4 - i, sym, main[main.symbol == sym].iloc[0], BLUE if i < 3 else GREY)
    axes[0].set_xlim(-8, 46)
    axes[0].axhline(1.5, color=GREY, lw=0.6)
    axes[0].set_title("Original stocks and two unseen stocks", fontweight="bold", loc="left")
    p = df.query("symbol=='core' and weight=='pooled' and block==1").set_index("sample")
    for i, (label, key) in enumerate(
        [
            ("All runs", "all"),
            ("Up to 2 ticks¹", "up_to_2_ticks"),
            ("Over 2 ticks", "above_2_ticks"),
            ("Drop top 1%", "no_largest_1pct"),
            ("After 28 Apr", "after_april28"),
        ]
    ):
        row(axes[1], 4 - i, label, p.loc[key], RED if i == 2 else BLUE)
    axes[1].set_xlim(-2, 21)
    axes[1].set_title("Original stocks, each run weighted equally", fontweight="bold", loc="left")
    fig.subplots_adjust(left=0.085, right=0.97, top=0.78, bottom=0.24, wspace=0.50)
    fig.text(0.017, 0.93, "The gain concentrates in expensive walks", fontsize=17, fontweight="bold")
    fig.text(
        0.017,
        0.035,
        "14 April–20 May 2025  •  Paired 95% day intervals  •  ¹ Positive walk beyond the best price. At zero walk both forecasts coincide.",
        fontsize=10,
    )
    save(fig, DEST / "forward.png")


if __name__ == "__main__":
    plot()
