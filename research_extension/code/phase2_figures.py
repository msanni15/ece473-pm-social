"""Phase 2 figures -> research_extension/figures/phase2/ (development -> validation results only)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import rx_common as rx

R = rx.EXT / "results/phase2"
F = rx.EXT / "figures/phase2"
F.mkdir(parents=True, exist_ok=True)
NAVY, ORANGE, GRAY, INK = "#2E3770", "#C8691C", "#8A8A8A", "#222222"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
res = pd.read_csv(R / "master_results.csv")


def forest(ax, d, labels, title, xlabel="Change in validation RMSE (%), 95% whole-game interval"):
    y = np.arange(len(d))[::-1]
    ax.axvline(0, color=GRAY, lw=1)
    col = np.where(d.rmse_ci_high < 0, NAVY, np.where(d.rmse_ci_low > 0, ORANGE, GRAY))
    ax.hlines(y, d.rmse_ci_low, d.rmse_ci_high, color=col, lw=2)
    ax.scatter(d.rmse_change_pct, y, color=col, s=22, zorder=3)
    for yi, v in zip(y, d.rmse_change_pct):
        ax.text(v, yi + .28, f"{v:+.2f}", ha="center", fontsize=7, color=INK)
    ax.set_yticks(y, labels)
    ax.set_ylim(-.7, len(d) - .2)
    ax.set_title(title, loc="left", fontsize=9, pad=10)
    ax.set_xlabel(xlabel, fontsize=8)


def fig_primary():
    prim = res[res.hypothesis == "primary"]
    price = prim[prim.target == "logodds_change"].copy()
    price["lab"] = price.comparison + "  [" + price.horizon.astype(str) + " min]"
    price = price.sort_values(["experiment", "horizon"])
    trade = prim[prim.target != "logodds_change"].copy()
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.4), gridspec_kw={"width_ratios": [1.4, 1]})
    forest(axes[0], price, price.lab, "Price: primary hypotheses (Holm within experiment)")
    forest(axes[1], trade, trade.comparison.str.replace("A2+ACT+CONTENT vs A2", "social vs market+game", regex=False) + "  [" + trade.target + "]",
           "Trading behaviour: primary hypotheses", "Change in validation RMSE of target (%)")
    fig.suptitle("Phase 2, development (62 games) -> validation (87 games). Navy = significant improvement; orange = significantly worse; gray = interval includes 0.",
                 x=.01, ha="left", fontsize=9)
    fig.tight_layout()
    fig.savefig(F / "fig_p2_primary_hypotheses.png", dpi=200)
    plt.close(fig)


def fig_groups():
    s = res[(res.experiment.isin(["E1_content", "E3_novelty", "E4_credibility", "E5_timing"])) & (res.hypothesis == "secondary")
            & (res.target == "logodds_change") & (res.horizon == 1) & ~res.comparison.str.contains(r"\[")]
    fig, ax = plt.subplots(figsize=(7.5, 5.5))
    forest(ax, s, s.comparison, "Individual feature groups, 1-minute price change (exploratory; BH-adjusted p in CSV)")
    fig.tight_layout()
    fig.savefig(F / "fig_p2_feature_groups_1min.png", dpi=200)
    plt.close(fig)


def fig_ablation():
    e = res[(res.experiment == "E8_combined") & (res.target == "logodds_change") & (res.horizon == 1)]
    add = e[e.comparison.str.startswith("add-one")].copy()
    drop = e[e.comparison.str.startswith("drop-one")].copy()
    add["g"] = add.comparison.str.extract(r"M2\+(\w+) vs")[0]
    drop["g"] = drop.comparison.str.extract(r"ALL-(\w+)$")[0]
    fig, axes = plt.subplots(1, 2, figsize=(11, 5), sharey=True)
    forest(axes[0], add, add.g, "Add-one: group added to market + game (M2)")
    forest(axes[1], drop, drop.g, "Drop-one: ALL vs ALL without the group (negative = group helps)")
    fig.tight_layout()
    fig.savefig(F / "fig_p2_ablation_1min.png", dpi=200)
    plt.close(fig)


def fig_trading():
    t = res[(res.experiment == "E7_trading") & res.comparison.isin(["A2 (+ game state) vs A1", "A2+ACT vs A2", "A2+ACT+CONTENT vs A2+ACT", "A2+ALL vs A2"])].copy()
    t["lab"] = t.target + ": " + t.comparison
    t = t.sort_values(["target", "comparison"])
    fig, ax = plt.subplots(figsize=(8, 7))
    forest(ax, t, t.lab, "Trading volume, trade count, realised volatility and order-flow targets", "Change in validation RMSE (%)")
    fig.tight_layout()
    fig.savefig(F / "fig_p2_trading.png", dpi=200)
    plt.close(fig)


def fig_events():
    p = pd.read_csv(R / "event_paths.csv")
    fig, ax = plt.subplots(figsize=(7.5, 4))
    styles = {"b_potentially_novel_availability": (NAVY, "-"), "b_repeated_availability": (GRAY, "--"),
              "c_credible_availability": (ORANGE, "-"), "c_fan_availability": (ORANGE, ":"),
              "d_strong_sentiment_no_recent_scoring": ("#555555", "-.")}
    for s, (c, ls) in styles.items():
        d = p[p.study == s]
        if len(d):
            ax.plot(d.k, d["mean"], ls, color=c, lw=1.8)
            ax.text(d.k.iloc[-1] + .3, d["mean"].iloc[-1], s.split("_", 1)[1].replace("_", " "), fontsize=7, va="center")
    ax.axvline(0, color=GRAY, lw=1)
    ax.axhline(0, color=GRAY, lw=.8)
    ax.set_xlabel("Minutes relative to the post minute")
    ax.set_ylabel("Log-odds move in the indicated direction")
    ax.set_title("Price paths around social-media events (dev + val; placebo intervals in event_studies.csv)", loc="left", fontsize=9)
    ax.set_xlim(-10, 24)
    fig.tight_layout()
    fig.savefig(F / "fig_p2_event_paths.png", dpi=200)
    plt.close(fig)


if __name__ == "__main__":
    for f in (fig_primary, fig_groups, fig_ablation, fig_trading, fig_events):
        try:
            f()
        except Exception as e:  # noqa: BLE001
            print("figure failed:", f.__name__, repr(e))
    print(sorted(x.name for x in F.iterdir()))
