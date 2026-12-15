"""Visual summaries. No private data or test predictions are used."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from pilot_collect import OUT, ROOT

FIG = ROOT / "figures/misimi"
FIG.mkdir(exist_ok=True, parents=True)
INK = "#132b40"
MUTED = "#536878"
TEAL = "#007970"
RUST = "#bb491d"
BLUE = "#395ca7"
plt.rcParams.update(
    {
        "text.color": INK,
        "axes.labelcolor": INK,
        "xtick.color": MUTED,
        "ytick.color": INK,
        "font.size": 11,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "axes.spines.bottom": False,
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
        "axes.titlepad": 13,
        "font.family": "DejaVu Sans",
    }
)


def header(label, title, description):
    f = plt.figure(figsize=(12, 6.4), facecolor="white")
    f.text(0.055, 0.925, label, color=TEAL, weight="bold", fontsize=10)
    f.text(0.055, 0.848, title, weight="bold", fontsize=21)
    f.text(0.055, 0.789, description, color=MUTED, fontsize=11)
    return f


def axis(ax, title, labels):
    ax.set_title(title, fontsize=12)
    ax.axvline(0, color="#748b99", linewidth=1.2)
    ax.grid(axis="x", color="#e3eaee", lw=0.8)
    ax.set_axisbelow(True)
    ax.set_yticks(range(len(labels)), labels)
    ax.set_ylim(len(labels) - 0.5, -0.5)
    ax.tick_params(length=0, pad=7)
    ax.xaxis.set_major_formatter(matplotlib.ticker.StrMethodFormatter("{x:g}%"))
    ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(nbins=5))
    ax.margins(x=0.15)


def save(f, name, note):
    f.text(
        0.055,
        0.095,
        "RMSE improvement     •     Positive values mean lower forecast error.",
        weight="bold",
        fontsize=10,
    )
    f.text(0.055, 0.048, note, color=MUTED, fontsize=9.5)
    f.savefig(FIG / (name + ".png"), dpi=180)
    plt.close(f)


def politics():
    f = header(
        "06    /    POLITICAL MARKETS                                      EXPLORATORY",
        "How much did Bluesky change forecast error?",
        "Texas, Michigan and Alaska Senate contracts   •   October 30 to November 3, UTC   •   Market and news controls",
    )
    a = f.add_axes([0.125, 0.245, 0.33, 0.407])
    b = f.add_axes([0.61, 0.245, 0.33, 0.407])
    initial = pd.read_csv(OUT / "politics_results.csv")
    for j, (file, label, color, marker) in enumerate(
        [
            ("politics_results", "Initial search", TEAL, "o"),
            ("politics_union_results", "Combined searches", RUST, "D"),
        ]
    ):
        x = pd.read_csv(OUT / (file + ".csv"))
        scores = (
            x[(x.subset == "all") & (x.model == "full")].set_index("horizon").loc[["1h", "6h", "24h"]]
        )
        a.scatter(
            scores.rmse_gain,
            np.arange(3) + (j - 0.5) * 0.22,
            color=color,
            marker=marker,
            s=55,
            label=label,
            zorder=3,
        )
    axis(a, "Pooled estimates", ["1 hour", "6 hours", "24 hours"])
    a.legend(loc="upper left", bbox_to_anchor=(-0.14, -0.15), fontsize=9, frameon=False, ncol=2)
    states = ["Texas", "Michigan", "Alaska"]
    d = initial[(initial.horizon == "1h") & (initial.model == "full")].set_index("subset").loc[states]
    b.barh(range(3), d.rmse_gain, height=0.38, color=TEAL)
    axis(b, "One hour by race, initial search", states)
    save(
        f,
        "politics",
        "Three races share one election. Differences are descriptive. Combined searches include additional posts found with shorter windows.",
    )


def platforms(tag="expanded"):
    table = pd.read_csv(OUT / f"platform_{tag}.csv")
    r = table.iloc[0]
    coverage = pd.read_csv(OUT / f"platform_{tag}_coverage.csv")
    n = coverage.loc[~coverage.fit, "matched_Bluesky_minutes"].sum()
    f = header(
        "02    /    NBA SOCIAL PLATFORMS                               EXPLORATORY",
        "Bluesky and Mastodon on the same game-minutes",
        f"{r.train_games} training games   •   {r.units} evaluation games   •   Relative to the market and game-state baseline",
    )
    for i, (mode, title) in enumerate(
        [("all", "All qualifying posts"), ("matched", "Equal volume in each minute")]
    ):
        a = f.add_axes([0.12 + i * 0.49, 0.25, 0.335, 0.4])
        for j, (site, c, m) in enumerate(
            [("Bluesky", BLUE, "o"), ("Mastodon", RUST, "D"), ("Both", TEAL, "s")]
        ):
            x = table[
                (table["mode"] == mode) & (table.reference == "M2") & (table.model == site)
            ].sort_values("horizon")
            y = np.arange(3) + (j - 1) * 0.23
            a.hlines(y, x.game_low, x.game_high, color=c, lw=1.4)
            a.scatter(x.rmse_gain, y, color=c, marker=m, label=site, s=42, zorder=3)
        axis(a, title, ["1 min", "5 min", "15 min"])
        if not i:
            a.legend(frameon=False, ncol=3, fontsize=9, bbox_to_anchor=(-0.15, -0.16), loc="upper left")
    save(
        f,
        "platforms_" + tag,
        f"Lines show 95% paired game-bootstrap intervals. Only {n} evaluation game-minutes had posts from both platforms before horizon filtering.",
    )


def common():
    d = pd.read_csv(OUT / "common_horizons.csv")
    f = header(
        "06    /    COMMON HORIZONS                                     EXPLORATORY",
        "Activity signals across markets",
        "Four shared features per market   •   Post count, author count, directional imbalance and lagged imbalance",
    )
    a = f.add_axes([0.15, 0.29, 0.76, 0.355])
    for j, (k, c, m, name) in enumerate(
        [
            ("nba_activity_gain", BLUE, "o", "NBA validation"),
            ("politics_activity_gain", TEAL, "D", "Senate initial"),
            ("politics_union_activity_gain", RUST, "s", "Senate combined"),
        ]
    ):
        a.scatter(d[k], np.arange(3) + (j - 1) * 0.22, color=c, marker=m, label=name, s=65, zorder=3)
    axis(a, "Change relative to each market’s own baseline", ["1 min", "5 min", "15 min"])
    a.legend(frameon=False, ncol=3, bbox_to_anchor=(0, -0.20), loc="upper left")
    save(
        f,
        "common",
        "Trade frequency, post coverage, time splits and baseline variables differ. These estimates cannot establish a difference between market types.",
    )


if __name__ == "__main__":
    politics()
    platforms()
    platforms("dev")
    common()
