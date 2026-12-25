"""The two charts in the README."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

BLUE, ORANGE, GRAY = "#257de0", "#f47230", "#9c9c9c"
INK, SOFT_INK, GRID = "#191919", "#666666", "#e7e7e7"
LINES = {
    "point_in_time": ("Point-in-time (honest)", BLUE),
    "cheating": ("Cheating", ORANGE),
    "benchmark": ("SPY", GRAY),
}


def clean_axes(ax, title):
    ax.set_title(title, loc="left", fontsize=11, color=INK)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color("#c2c2c2")
    ax.tick_params(colors=SOFT_INK, length=0)


def add_heading(fig, text):
    fig.suptitle(text, x=0.01, ha="left", fontsize=13, fontweight="bold", color=INK)


def plot_growth(daily_by_period, titles, path):
    """Growth of 1 dollar after costs. Each panel starts again at 1."""
    fig, axes = plt.subplots(1, len(daily_by_period), figsize=(11, 4.4), squeeze=False)
    for ax, (period, daily) in zip(axes[0], daily_by_period.items()):
        wealth = (1 + daily).cumprod()
        for column in ["benchmark", "cheating", "point_in_time"]:
            label, color = LINES[column]
            ax.plot(wealth.index, wealth[column], color=color, linewidth=2, label=label)
        clean_axes(ax, titles[period])
        ax.yaxis.set_major_formatter("${x:.2f}")
    handles, labels = axes[0][0].get_legend_handles_labels()
    fig.legend(handles[::-1], labels[::-1], loc="upper right", ncols=3, frameon=False, labelcolor=SOFT_INK)
    add_heading(fig, "Growth of $1 after trading costs")
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


def plot_random(random_by_period, honest_by_period, titles, path):
    """Where the honest signal lands among random signals."""
    fig, axes = plt.subplots(1, len(random_by_period), figsize=(11, 4), squeeze=False, sharex=True, sharey=True)
    for ax, (period, sharpes) in zip(axes[0], random_by_period.items()):
        ax.hist(sharpes, bins=30, color=BLUE, edgecolor="white", linewidth=1)
        honest = honest_by_period[period]
        ax.axvline(honest, color=SOFT_INK, linewidth=1.5, linestyle=(0, (6, 4)))
        ax.annotate(
            f"My signal: {honest:.2f}", (honest, 0.97), xycoords=("data", "axes fraction"),
            xytext=(6, 0), textcoords="offset points", va="top", color=INK,
        )
        clean_axes(ax, titles[period])
        ax.set_xlabel("Sharpe ratio after costs", color=SOFT_INK)
    axes[0][0].set_ylabel("Number of random signals", color=SOFT_INK)
    add_heading(fig, f"My signal against {len(sharpes):,} random signals")
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)
