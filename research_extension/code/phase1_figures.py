"""Phase 1 figures (PNG, 200 dpi) -> research_extension/figures/phase1/.

Palette: navy (primary series) and burnt orange (second series) - a blue/orange pair that
stays distinguishable under the common colour-vision deficiencies; gray for reference lines.
Identity is always also given by labels, never by colour alone.
"""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import rx_common as rx

R = rx.EXT / "results/phase1"
F = rx.EXT / "figures/phase1"
F.mkdir(parents=True, exist_ok=True)
NAVY, ORANGE, GRAY, INK = "#2E3770", "#C8691C", "#8A8A8A", "#222222"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#555555", "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK})

LABELS = {"V0_original_exact_sample_rule": "Original (published sample)",
          "V0_original_reproduced": "Original (per-horizon rows)",
          "V1_trades_only_price": "+ trade-only prices",
          "V2_observable_at_timestamps": "+ observable-time posts",
          "V3_standardized_queries": "+ standardized queries",
          "V3b_standardized_queries_no_relevance_rule": "  (queries, no relevance rule)",
          "V4_all_corrections": "All corrections"}


def forest(ax, d, title):
    y = np.arange(len(d))[::-1]
    ax.axvline(0, color=GRAY, lw=1)
    ax.hlines(y, d.rmse_ci_low, d.rmse_ci_high, color=NAVY, lw=2)
    ax.plot(d.rmse_change_pct, y, "o", color=NAVY, ms=6)
    for yi, (_, r) in zip(y, d.iterrows()):
        ax.text(r.rmse_change_pct, yi + .22, f"{r.rmse_change_pct:+.2f}%", fontsize=8, color=INK, ha="center")
    ax.set_yticks(y, [LABELS[v] for v in d.variant])
    ax.set_title(title, loc="left", fontsize=10, color=INK)
    ax.set_xlabel("Change in next-minute RMSE (%), 95% whole-game interval")


def fig_corrections():
    v = pd.read_csv(R / "corrections/variant_comparisons.csv")
    v = v[(v.estimator == "ridge") & (v.horizon == 1)]
    order = list(LABELS)
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8), sharey=True)
    for ax, (m, b, t) in zip(axes, [("M2", "M0", "Market + game state vs no change"),
                                    ("M3", "M2", "Adding Bluesky activity (M3 vs M2)")]):
        d = v[(v.model == m) & (v.vs == b)].set_index("variant").loc[order].reset_index()
        forest(ax, d, t)
    fig.suptitle("Original vs corrected results, 34 November games (exploratory). Left of 0 = more accurate.",
                 x=.01, ha="left", fontsize=10, color=INK)
    fig.tight_layout()
    fig.savefig(F / "fig_p1_corrections_forest.png", dpi=200)
    plt.close(fig)


def fig_power():
    g = pd.read_csv(R / "power/game_level_mde.csv")
    g = g[(g.model == "M3") & (g.vs == "M2")]
    fig, ax = plt.subplots(figsize=(6.5, 3.8))
    styles = {1: (NAVY, "-"), 5: (ORANGE, "-"), 15: (GRAY, "--")}
    for h, (c, ls) in styles.items():
        d = g[g.horizon == h].sort_values("test_games")
        ax.plot(d.test_games, d.mde_pct_80power, ls, color=c, lw=2, marker="o", ms=4)
        ax.text(d.test_games.iloc[-1] + 6, d.mde_pct_80power.iloc[-1], f"{h}-min", color=INK, va="center", fontsize=9)
    for x, lab in [(34, "original test"), (84, "validation"), (250, "proposed test")]:
        ax.axvline(x, color="#DDDDDD", lw=1, zorder=0)
        ax.text(x + 3, .36, lab, fontsize=8, color=GRAY, rotation=90, va="bottom")
    ax.set_xlabel("Number of test games")
    ax.set_ylabel("Minimum detectable RMSE improvement (%)")
    ax.set_title("Detectable Bluesky effect (80% power, 5% two-sided)", loc="left", fontsize=10)
    ax.set_xlim(20, 400)
    fig.tight_layout()
    fig.savefig(F / "fig_p1_power_mde.png", dpi=200)
    plt.close(fig)


def fig_queries():
    c = pd.read_csv(R / "query_validation/coverage_original_vs_standardized.csv")
    s = c.groupby("original_quoted_full_name")[["orig_per_min", "std_retained_per_min"]].mean()
    fig, ax = plt.subplots(figsize=(6.5, 3.4))
    groups = ["Teams originally searched\nby nickname", "Teams originally searched\nby quoted full name"]
    x = np.arange(2)
    vals_o = [s.loc[False, "orig_per_min"], s.loc[True, "orig_per_min"]]
    vals_s = [s.loc[False, "std_retained_per_min"], s.loc[True, "std_retained_per_min"]]
    ax.bar(x - .18, vals_o, .34, color=GRAY, label="Original queries")
    ax.bar(x + .18, vals_s, .34, color=NAVY, label="Standardized queries (relevance-retained)")
    for xi, vo, vs in zip(x, vals_o, vals_s):
        ax.text(xi - .18, vo + .01, f"{vo:.3f}", ha="center", fontsize=8)
        ax.text(xi + .18, vs + .01, f"{vs:.3f}", ha="center", fontsize=8)
    ax.set_xticks(x, groups)
    ax.set_ylabel("In-game posts per minute per team")
    ax.set_title("Query standardization removes most of the 12.8x coverage gap (66 games)", loc="left", fontsize=10)
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(F / "fig_p1_query_coverage.png", dpi=200)
    plt.close(fig)


def fig_dataset():
    p = rx.EXT / "data/processed/expanded/games_eligibility.csv"
    if not p.exists():
        return
    t = pd.read_csv(p)
    t["date"] = pd.to_datetime(t.game_date_local)
    fig, ax = plt.subplots(figsize=(10, 3.4))
    cols = {"development": NAVY, "validation": ORANGE, "test": GRAY}
    dates = pd.Index(sorted(t.date.unique()))
    piv = (t[t.eligible_social].groupby(["date", "split"]).size().unstack(fill_value=0)
           .reindex(index=dates, columns=list(cols), fill_value=0))
    b = np.zeros(len(piv))
    for sp, c in cols.items():
        ax.bar(piv.index, piv[sp], bottom=b, color=c, width=.8, label=f"{sp} ({int(piv[sp].sum())} games)")
        b += piv[sp].to_numpy()
    inel = t[~t.eligible_social].groupby("date").size().reindex(dates, fill_value=0)
    pos = inel.to_numpy() > 0
    if pos.any():
        ax.bar(dates[pos], inel.to_numpy()[pos], bottom=b[pos], color="white", edgecolor=INK, hatch="///", width=.8,
               label=f"ineligible ({int(inel.sum())})")
    ax.axvline(pd.Timestamp("2026-11-10 12:00"), color=INK, lw=1, ls=":")
    ax.text(pd.Timestamp("2026-11-11 06:00"), 15.5, "test period starts Nov 11", fontsize=8, va="bottom")
    ax.set_ylim(0, 17)
    ax.set_ylabel("Games per date")
    ax.set_title("Expanded 2026-27 dataset: eligible games by date and frozen split", loc="left", fontsize=10, pad=24)
    ax.legend(frameon=False, fontsize=8, ncol=4, loc="lower left", bbox_to_anchor=(0, 1.0))
    fig.tight_layout()
    fig.savefig(F / "fig_p1_dataset_coverage.png", dpi=200)
    plt.close(fig)


def fig_benchmarks():
    p = R / "benchmarks/benchmark_comparisons.csv"
    if not p.exists():
        return
    b = pd.read_csv(p)
    b = b[(b.analysis == "dev66->validation") & (b.estimator == "ridge")]
    pairs = [("M1", "M0", "Market vs no change"), ("M2", "M0", "Market + game vs no change"),
             ("M3", "M2", "Adding Bluesky (M3 vs M2)")]
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.2), sharey=True)
    for ax, (m, r, t) in zip(axes, pairs):
        d = b[(b.model == m) & (b.vs == r)].sort_values("horizon")
        y = np.arange(len(d))[::-1]
        ax.axvline(0, color=GRAY, lw=1)
        ax.hlines(y, d.rmse_ci_low, d.rmse_ci_high, color=NAVY, lw=2)
        ax.plot(d.rmse_change_pct, y, "o", color=NAVY)
        for yi, (_, rr) in zip(y, d.iterrows()):
            ax.text(rr.rmse_change_pct, yi - .32, f"{rr.rmse_change_pct:+.2f}%  (MAE {rr.mae_change_pct:+.1f}%)",
                    fontsize=8, ha="center", va="top")
        ax.set_yticks(y, [f"{h}-min" for h in d.horizon])
        ax.set_ylim(-.8, len(d) - .5)
        ax.set_title(t, loc="left", fontsize=10, pad=8)
        ax.set_xlabel("RMSE change (%), 95% interval")
    n, ntr = int(b.n_games.iloc[0]), int(b.n_train_games.iloc[0])
    fig.suptitle(f"Benchmarks on corrected data: trained on {ntr} eligible development games, evaluated on {n} validation games",
                 x=.01, ha="left", fontsize=10)
    fig.tight_layout()
    fig.savefig(F / "fig_p1_benchmarks_validation.png", dpi=200)
    plt.close(fig)


if __name__ == "__main__":
    fig_corrections(); fig_power(); fig_queries(); fig_dataset(); fig_benchmarks()
    print(sorted(p.name for p in F.iterdir()))
