"""Final reporting: validation-vs-test table and final figures (reads results only; fits nothing)."""
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import rx_common as rx

R = rx.EXT / "results"
F = rx.EXT / "figures/final"
F.mkdir(parents=True, exist_ok=True)
NAVY, ORANGE, GRAY, INK, TEAL = "#2E3770", "#C8691C", "#8A8A8A", "#222222", "#3B8EA5"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})


def norm(s):
    s = re.sub(r"^R\d: ", "", s)
    s = s.replace(" (novel vs repeated)", "").replace(" (credible vs fan)", "").replace("periods]", "minutes]")
    s = s.replace("M3 (original activity) vs M2", "M3 (activity) vs M2").replace("A1 vs training mean", "A1 market history vs training mean")
    s = s.replace("A2 vs A1", "A2 (+ game state) vs A1")
    return s


def load(path, label):
    d = pd.read_csv(path)
    d = d[d.get("subset", pd.Series("all", index=d.index)).fillna("all") == "all"] if "subset" in d else d
    d["key"] = d.comparison.map(norm) + " | " + d.target + " | " + d.horizon.astype(str)
    cols = ["key", "rmse_change_pct", "rmse_ci_low", "rmse_ci_high", "p_signflip_rmse", "mae_change_pct", "n_games", "n_rows"]
    if "prob_rmse_change_pct" in d:
        cols.append("prob_rmse_change_pct")
    return d[cols].rename(columns={c: f"{c}_{label}" for c in cols if c != "key"}).drop_duplicates("key")


def main():
    test = pd.read_csv(R / "final/master_final_results.csv")
    test["key"] = test.comparison.map(norm) + " | " + test.target + " | " + test.horizon.astype(str)
    val = load(R / "phase2/master_results.csv", "validation")
    dev = load(R / "final_devinternal/master_final_results.csv", "dev_internal")
    vt = test.merge(val, on="key", how="left").merge(dev, on="key", how="left")
    vt["same_direction_val_test"] = np.sign(vt.rmse_change_pct) == np.sign(vt.rmse_change_pct_validation)
    keep = ["experiment", "comparison", "hypothesis", "holm_family", "target", "horizon",
            "rmse_change_pct_dev_internal", "rmse_ci_low_dev_internal", "rmse_ci_high_dev_internal",
            "rmse_change_pct_validation", "rmse_ci_low_validation", "rmse_ci_high_validation",
            "rmse_change_pct", "rmse_ci_low", "rmse_ci_high", "p_signflip_rmse", "p_holm", "p_bh_secondary", "verdict",
            "same_direction_val_test", "n_games", "n_rows"]
    vt[keep].rename(columns={"rmse_change_pct": "rmse_change_pct_test", "rmse_ci_low": "rmse_ci_low_test",
                             "rmse_ci_high": "rmse_ci_high_test", "n_games": "n_games_test", "n_rows": "n_rows_test"}).to_csv(
        R / "final/validation_vs_test.csv", index=False)

    # Figure 1: primary + reference, dev-internal / validation / test intervals
    prim = vt[vt.hypothesis.isin(["primary"]) | vt.comparison.str.startswith("R2")].copy()
    prim["lab"] = prim.comparison.str.replace("R2: ", "", regex=False) + "  [" + prim.target.str.replace("logodds_change", "price") + ", " + prim.horizon.astype(str) + "m]"
    prim = prim.sort_values(["experiment", "target", "horizon"])
    fig, ax = plt.subplots(figsize=(10, 9))
    y = np.arange(len(prim))[::-1]
    ax.axvline(0, color=GRAY, lw=1)
    for off, sfx, col, name in [(.25, "_dev_internal", TEAL, "development-internal (31→31 games)"),
                                (0, "_validation", GRAY, "validation (62→87)"), (-.25, "", NAVY, "TEST (149→202)")]:
        m, lo, hi = prim[f"rmse_change_pct{sfx}"], prim[f"rmse_ci_low{sfx}"], prim[f"rmse_ci_high{sfx}"]
        ok = m.notna()
        ax.hlines(y[ok] + off, lo[ok], hi[ok], color=col, lw=2 if sfx == "" else 1.3, label=name)
        ax.scatter(m[ok], y[ok] + off, color=col, s=18 if sfx == "" else 10, zorder=3)
    for yi, v in zip(y, prim.rmse_change_pct):
        ax.text(v, yi - .55, f"{v:+.2f}", ha="center", fontsize=6.5, color=NAVY)
    ax.set_yticks(y, prim.lab)
    ax.set_xlabel("Change in RMSE (%), 95% whole-game interval (negative = social features improve forecasts)")
    ax.set_title("Primary hypotheses: development-internal, validation and final TEST", loc="left")
    ax.legend(frameon=False, loc="upper right", bbox_to_anchor=(1.0, 0.80), fontsize=8)
    fig.tight_layout()
    fig.savefig(F / "fig_final_primary_dev_val_test.png", dpi=200)
    plt.close(fig)

    # Figure 2: test ablation (1 min)
    e = test[(test.experiment == "H8_combined") & (test.horizon == 1) & (test.hypothesis == "secondary")]
    fig, axes = plt.subplots(1, 2, figsize=(11, 5), sharey=True)
    for ax, pref, title in [(axes[0], "add-one", "Add-one: M2 + group vs M2 (test, 1 min)"),
                            (axes[1], "drop-one", "Drop-one: ALL vs ALL without group (test, 1 min; negative = group helps)")]:
        d = e[e.comparison.str.startswith(pref)].copy()
        d["g"] = d.comparison.str.extract(r"(?:M2\+|ALL-)(\w+)(?: vs M2)?$")[0]
        yy = np.arange(len(d))[::-1]
        col = np.where(d.rmse_ci_high < 0, NAVY, np.where(d.rmse_ci_low > 0, ORANGE, GRAY))
        ax.axvline(0, color=GRAY, lw=1)
        ax.hlines(yy, d.rmse_ci_low, d.rmse_ci_high, color=col, lw=2)
        ax.scatter(d.rmse_change_pct, yy, color=col, s=18)
        ax.set_yticks(yy, d.g)
        ax.set_title(title, loc="left", fontsize=9)
        ax.set_xlabel("Change in test RMSE (%)")
    fig.tight_layout()
    fig.savefig(F / "fig_final_ablation_test.png", dpi=200)
    plt.close(fig)

    # Figure 3: trading (test) - social comparisons and market/game references on separate scales
    tr = test[test.experiment == "H7_trading"]
    fig, axes = plt.subplots(1, 2, figsize=(12, 7), gridspec_kw={"width_ratios": [1.5, 1]})
    for ax, comps, title in [
            (axes[0], ["A2+ACT vs A2", "A2+ACT+CONTENT vs A2", "A2+ACT+TIMING vs A2+ACT", "A2+ALL vs A2"],
             "Adding Bluesky features to A2 (market + game state)"),
            (axes[1], ["R7: A1 vs training mean", "R7: A2 vs A1"], "References: market history and game state")]:
        t = tr[tr.comparison.isin(comps)].copy()
        t["lab"] = t.target + ": " + t.comparison.str.replace("R7: ", "", regex=False)
        t = t.sort_values(["target", "comparison"])
        yy = np.arange(len(t))[::-1]
        col = np.where(t.rmse_ci_high < 0, NAVY, np.where(t.rmse_ci_low > 0, ORANGE, GRAY))
        ax.axvline(0, color=GRAY, lw=1)
        ax.hlines(yy, t.rmse_ci_low, t.rmse_ci_high, color=col, lw=2)
        ax.scatter(t.rmse_change_pct, yy, color=col, s=18)
        ax.set_yticks(yy, t.lab, fontsize=7.5)
        ax.set_xlabel("Change in test RMSE of the target (%)")
        ax.set_title(title, loc="left", fontsize=9)
    fig.suptitle("Trading behaviour on the 202 test games (navy = interval below 0, orange = above 0, gray = includes 0)",
                 x=0.01, ha="left", fontsize=9)
    fig.tight_layout()
    fig.savefig(F / "fig_final_trading_test.png", dpi=200)
    plt.close(fig)

    # Figure 5: robustness of the primary comparisons across pre-specified sensitivities
    sens = pd.read_csv(R / "final/sensitivity_results.csv")
    allp = pd.read_csv(R / "final_allposts/master_final_results.csv")
    allp = allp[allp.hypothesis == "primary"].assign(subset="all retrieved posts")
    main = test[test.hypothesis == "primary"].assign(subset="primary (202 games)")
    sens = sens[sens.experiment.str.startswith("H")]
    rb = pd.concat([main, sens.assign(subset=sens.subset.map({"core110_eligible": "core-110 (107 games)",
                                                               "exclude_espn_flagged": "ESPN-flagged excluded (195)",
                                                               "OLS": "OLS instead of ridge"})), allp])
    rb["lab"] = rb.comparison + "  [" + rb.target.str.replace("logodds_change", "price") + ", " + rb.horizon.astype(str) + "m]"
    order = main.sort_values(["experiment", "target", "horizon"])
    labs = list((order.comparison + "  [" + order.target.str.replace("logodds_change", "price") + ", " + order.horizon.astype(str) + "m]"))
    subs = [("primary (202 games)", NAVY), ("core-110 (107 games)", TEAL), ("ESPN-flagged excluded (195)", GRAY),
            ("OLS instead of ridge", "#555555"), ("all retrieved posts", ORANGE)]
    fig, ax = plt.subplots(figsize=(10, 9))
    y = np.arange(len(labs))[::-1]
    ax.axvline(0, color=GRAY, lw=1)
    for i, (sname, col) in enumerate(subs):
        d = rb[rb.subset == sname].set_index("lab").reindex(labs)
        off = 0.3 - i * 0.15
        ok = d.rmse_change_pct.notna().to_numpy()
        ax.hlines(y[ok] + off, d.rmse_ci_low[ok], d.rmse_ci_high[ok], color=col, lw=2 if i == 0 else 1.1, label=sname)
        ax.scatter(d.rmse_change_pct[ok], y[ok] + off, color=col, s=14 if i == 0 else 7, zorder=3)
    ax.set_yticks(y, labs, fontsize=7.5)
    ax.set_xlabel("Change in test RMSE (%), 95% whole-game interval (negative = social features improve forecasts)")
    ax.set_title("Primary hypotheses on the test games under each pre-specified sensitivity", loc="left")
    ax.legend(frameon=False, loc="upper right", bbox_to_anchor=(1.0, 0.80), fontsize=8)
    fig.tight_layout()
    fig.subplots_adjust(left=0.31)
    fig.savefig(F / "fig_final_robustness_test.png", dpi=200)
    plt.close(fig)

    # Figure 4: event paths, validation vs test
    pv = pd.read_csv(R / "phase2/event_paths.csv").assign(sample="validation+dev")
    pt = pd.read_csv(R / "final/event_paths.csv").assign(sample="test")
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), sharey=True)
    styles = {"b_potentially_novel_availability": (NAVY, "-"), "b_repeated_availability": (GRAY, "--"),
              "c_credible_availability": (ORANGE, "-"), "c_fan_availability": (ORANGE, ":"),
              "d_strong_sentiment_no_recent_scoring": ("#555555", "-.")}
    for ax, d, title in [(axes[0], pv, "Development + validation games"), (axes[1], pt, "TEST games (202)")]:
        for s, (c, ls) in styles.items():
            x = d[d.study == s]
            if len(x):
                ax.plot(x.k, x["mean"], ls, color=c, lw=1.7, label=s.split("_", 1)[1].replace("_", " "))
        ax.axvline(0, color=GRAY, lw=1); ax.axhline(0, color=GRAY, lw=.8)
        ax.set_title(title, loc="left", fontsize=9); ax.set_xlabel("Minutes relative to the post minute")
    axes[0].set_ylabel("Log-odds move in the indicated direction")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, frameon=False, fontsize=8, loc="lower center", ncol=5)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    fig.savefig(F / "fig_final_event_paths.png", dpi=200)
    plt.close(fig)
    print(vt[vt.hypothesis == "primary"][["comparison", "target", "horizon", "rmse_change_pct_dev_internal",
                                          "rmse_change_pct_validation", "rmse_change_pct", "p_holm", "verdict"]].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
