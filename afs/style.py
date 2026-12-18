"""Chart style: warm white, ink, one red accent, grey for context. Importing it applies it."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SURFACE, INK, MUTED, GRID, RED, GREY, BLUE = "#FAFAF8", "#1E1E1E", "#6B6862", "#ECE8E0", "#B5232A", "#8C8577", "#2F6FB0"
plt.rcParams.update({
    "font.size": 12, "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "axes.edgecolor": GRID, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED, "text.color": INK,
    "xtick.major.size": 0, "ytick.major.size": 0, "axes.grid": True, "grid.color": GRID, "axes.axisbelow": True,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "axes.titlesize": 13, "axes.titlelocation": "left", "axes.titlepad": 12, "lines.linewidth": 2,
    "legend.frameon": False, "legend.fontsize": 11,
})


def save(fig, path):
    fig.savefig(path, dpi=160, bbox_inches="tight", pad_inches=0.15)
    plt.close(fig)
