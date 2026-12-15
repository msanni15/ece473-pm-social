"""Master results table across all six experiments (reads saved results only; fits nothing).

Convention everywhere: % change in forecasting error (RMSE of the target), negative = improvement.
Inputs : results/final/consolidated_results.csv, results/final/event_studies.csv (NBA, Alicia)
         results/misimi_standardized/... (Experiments 2 and 6, Misimi; standardized copies of her CSVs)
Outputs: results/final/master_research_table.csv, docs/master_results_table.md, figures/final/fig_final_exp2_exp6.png
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import rx_common as rx

R = rx.EXT / "results"
MS = R / "misimi_standardized"
NAVY, ORANGE, GRAY, TEAL = "#2E3770", "#C8691C", "#8A8A8A", "#3B8EA5"
EXP = {"H1_content": "E1 content", "H3_novelty": "E3 novelty", "H4_credibility": "E4 credibility", "H5_timing": "E5 timing",
       "H8_combined": "Combined (all 45 features)", "H7_trading": "Trading behaviour", "reference": "Reference"}
LEVEL = {"primary": "holdout-confirmed (pre-specified; 149 -> 202 test games)", "reference": "holdout (reference comparison)"}


def nba():
    t = pd.read_csv(R / "final/consolidated_results.csv")
    t = t[(t.role == "primary") | t.comparison.str.startswith(("R1", "R2"))]
    out = pd.DataFrame({
        "experiment": t.experiment.map(EXP).fillna(t.experiment), "owner": "Alicia",
        "comparison": t.comparison, "reference_model": t.reference_model, "augmented_model": t.augmented_model,
        "target": t.target.replace({"logodds_change": "price (log-odds change)"}), "horizon": t.horizon.astype(str) + " min",
        "train_to_eval": "149 -> 202 games", "eval_rows": t.n_rows, "val_change_pct": t.val_rmse_change_pct,
        "change_pct": t.rmse_change_pct, "ci_low": t.rmse_ci_low, "ci_high": t.rmse_ci_high,
        "mae_change_pct": t.mae_change_pct, "prob_rmse_change_pct": t.prob_rmse_change_pct,
        "p_raw": t.p_signflip_rmse, "p_adjusted": t.p_holm, "adjustment": "Holm within family",
        "practical_threshold_pct": 0.5, "status": t.status, "robustness": t.robustness,
        "notes": t.robustness_checks_failed.fillna("").where(t.robustness_checks_failed.notna(), "") + np.where(t.notes.notna(), " | " + t.notes.fillna(""), "")})
    out["evidence_level"] = np.where(t.role == "primary", LEVEL["primary"], LEVEL["reference"])
    rv = (t.target == "rv5") & (t.role == "primary")
    out.loc[rv.to_numpy(), "evidence_level"] = "holdout (pre-specified) - suggestive and fragile; not replicated in validation"
    out.loc[rv.to_numpy(), "status"] = "supported under the pre-specified rule; suggestive and fragile"
    return out


def exp2():
    rows = []
    for fname, mode_lab, games, level in [("platform_expanded.csv", "62 -> 87 validation games", None, "validation-only (exploratory)"),
                                          ("platform_forward.csv", "31 Oct dev -> 36 Nov val games (forward check)", None, "validation-only (exploratory forward check)")]:
        d = pd.read_csv(MS / "misimi" / fname)
        d = d[(d["mode"] == "all") & (((d.model == "Bluesky") & (d.reference == "M2")) | ((d.model == "Mastodon") & (d.reference == "M2"))
                                      | ((d.model == "Both") & (d.reference == "Bluesky")))]
        if "forward" in fname:
            d = d[d.horizon == 1]
        for r in d.itertuples():
            st = ("not supported (worse; Holm p >= 0.05)" if r.rmse_change_ci_low_game > 0 else
                  "not supported (no detectable effect)") if (pd.isna(r.holm) or r.holm >= 0.05) else "check"
            rows.append({"experiment": "E2 cross-platform (Bluesky vs Mastodon)", "owner": "Misimi",
                         "comparison": f"{'Both' if r.model == 'Both' else r.model} vs {r.reference}",
                         "reference_model": "M2 (market + game state)" if r.reference == "M2" else "M2 + Bluesky activity (4)",
                         "augmented_model": {"Bluesky": "M2 + Bluesky activity (4)", "Mastodon": "M2 + Mastodon activity (4)",
                                             "Both": "M2 + Bluesky + Mastodon activity (8)"}[r.model],
                         "target": "price (log-odds change)", "horizon": f"{r.horizon} min", "train_to_eval": mode_lab, "eval_rows": r.n,
                         "val_change_pct": np.nan, "change_pct": r.rmse_change_pct, "ci_low": r.rmse_change_ci_low_game,
                         "ci_high": r.rmse_change_ci_high_game, "mae_change_pct": r.mae_change_pct, "prob_rmse_change_pct": r.prob_rmse_change_pct,
                         "p_raw": r.signflip, "p_adjusted": r.holm, "adjustment": "Holm across 9 planned contrasts" if "expanded" in fname else "Holm across 9 planned contrasts (forward run)",
                         "practical_threshold_pct": np.nan, "status": st, "robustness": "", "evidence_level": level,
                         "notes": "Mastodon sparse: 55 of 12,529 one-minute rows had both platforms" if r.model != "Bluesky" else ""})
    return pd.DataFrame(rows)


def exp6():
    rows = []
    for search, fname in [("initial search", "politics_results.csv"), ("broader search", "politics_union_results.csv")]:
        d = pd.read_csv(MS / "misimi" / fname)
        d = d[(d.subset == "all") & (d.model == "full") & d.horizon.isin(["1h", "6h", "24h"])]
        for r in d.itertuples():
            rows.append({"experiment": "E6 political markets (3 Senate races)", "owner": "Misimi",
                         "comparison": f"full social vs market + news ({search})", "reference_model": "market + news baseline",
                         "augmented_model": "baseline + activity, topic, tone, repetition, linked-source and timing features",
                         "target": "price (log-odds change)", "horizon": r.horizon + (" (primary)" if r.horizon == "1h" else ""),
                         "train_to_eval": f"Oct 20-29 -> Oct 30-Nov 3 ({r.units} contracts)", "eval_rows": r.n, "val_change_pct": np.nan,
                         "change_pct": r.rmse_change_pct, "ci_low": np.nan, "ci_high": np.nan, "mae_change_pct": r.mae_change_pct,
                         "prob_rmse_change_pct": r.prob_rmse_change_pct, "p_raw": np.nan, "p_adjusted": np.nan,
                         "adjustment": "none (one election; no valid significance test)", "practical_threshold_pct": np.nan,
                         "status": "not supported (worse)" if r.rmse_change_pct > 0 else "descriptive improvement vs fitted baseline only",
                         "robustness": "", "evidence_level": "descriptive (exploratory)", "notes": ""})
    h = pd.read_csv(MS / "misimi_review" / "senate_horizons.csv")
    h = h[(h.search == "union") & (h.scheme == "original") & (h.model == "full") & (h.reference == "no_change")]
    for r in h.itertuples():
        rows.append({"experiment": "E6 political markets (3 Senate races)", "owner": "Misimi",
                     "comparison": "full social vs no change (broader search)", "reference_model": "no change (current price)",
                     "augmented_model": "full social model", "target": "price (log-odds change)", "horizon": f"{r.hours}h",
                     "train_to_eval": "Oct 20-29 -> Oct 30-Nov 3 (3 contracts)", "eval_rows": r.n, "val_change_pct": np.nan,
                     "change_pct": r.rmse_change_pct, "ci_low": np.nan, "ci_high": np.nan, "mae_change_pct": r.mae_change_pct,
                     "prob_rmse_change_pct": r.prob_rmse_change_pct, "p_raw": np.nan, "p_adjusted": np.nan,
                     "adjustment": "none", "practical_threshold_pct": np.nan,
                     "status": "worse than no change" if r.rmse_change_pct > 0 else "better than no change (descriptive)",
                     "robustness": "6h gain fails a wrong-race check (docs/19)" if r.hours == 6 else "", "evidence_level": "descriptive (exploratory)", "notes": ""})
    return pd.DataFrame(rows)


def events():
    e = pd.read_csv(R / "final/event_studies.csv").set_index("study").loc["c_credible_availability"]
    return pd.DataFrame([{"experiment": "E4 credibility (event study)", "owner": "Alicia",
                          "comparison": "signed 1-min log-odds move after credible-source availability posts (pre-specified replication)",
                          "reference_model": "placebo minutes in the same games", "augmented_model": "", "target": "log-odds move (not % change)",
                          "horizon": "1 min", "train_to_eval": "thresholds from development; 202 test games", "eval_rows": int(e.events),
                          "val_change_pct": 0.049, "change_pct": e.post_1min_mean, "ci_low": e.post_1min_ci_low, "ci_high": e.post_1min_ci_high,
                          "mae_change_pct": np.nan, "prob_rmse_change_pct": np.nan, "p_raw": e.p_placebo_ge_actual_1min, "p_adjusted": np.nan,
                          "adjustment": "single pre-specified window; placebo p", "practical_threshold_pct": np.nan,
                          "status": "not confirmed", "robustness": "", "evidence_level": "exploratory replication on holdout (automated, unverified events)",
                          "notes": "development + validation: +0.049 [+0.002, +0.103] on 76 events (1 of 18 windows)"}])


def f(x, d=2):
    return "—" if pd.isna(x) else f"{x:+.{d}f}"


def p(x):
    return "—" if pd.isna(x) else ("<0.001" if x < 0.001 else f"{x:.3f}")


def figure(m):
    e2 = m[m.experiment.str.startswith("E2") & m.train_to_eval.str.startswith("62")].copy()
    e6 = m[m.experiment.str.startswith("E6") & m.comparison.str.contains("market")].copy()
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), gridspec_kw={"width_ratios": [1.2, 1]})
    ax = axes[0]
    e2["lab"] = e2.comparison + ", " + e2.horizon
    e2 = e2.sort_values(["comparison", "horizon"], key=lambda s: s.str.extract(r"(\d+)")[0].astype(float) if s.name == "horizon" else s)
    y = np.arange(len(e2))[::-1]
    col = np.where(e2.ci_high < 0, NAVY, np.where(e2.ci_low > 0, ORANGE, GRAY))
    ax.axvline(0, color=GRAY, lw=1)
    ax.hlines(y, e2.ci_low, e2.ci_high, color=col, lw=2)
    ax.scatter(e2.change_pct, y, color=col, s=18, zorder=3)
    ax.set_yticks(y, e2.lab, fontsize=8)
    ax.set_xlabel("Change in RMSE (%), 95% game-bootstrap interval (negative = better)")
    ax.set_title("E2 cross-platform, validation only (62 -> 87 games)\nno contrast passes Holm (min adjusted p = 0.082)", loc="left", fontsize=9)
    ax = axes[1]
    for k, (search, c) in enumerate([("initial search", GRAY), ("broader search", NAVY)]):
        d = e6[e6.comparison.str.contains(search)]
        hrs = [int(h.split("h")[0]) for h in d.horizon]
        x = np.arange(3) + (k - 0.5) * 0.35
        ax.bar(x, d.change_pct, width=0.33, color=c, label=search)
        for xi, v in zip(x, d.change_pct):
            ax.text(xi, v + (0.15 if v >= 0 else -0.35), f"{v:+.2f}", ha="center", fontsize=7.5)
    ax.axhline(0, color=GRAY, lw=1)
    ax.set_ylim(e6.change_pct.min() - 0.8, e6.change_pct.max() + 0.6)
    ax.set_xticks(np.arange(3), ["1 h (primary)", "6 h", "24 h"])
    ax.set_ylabel("Change in RMSE vs market + news baseline (%)")
    ax.set_title("E6 Senate markets, descriptive (3 contracts, one election)\nno intervals or tests; 24 h model is 38% worse than no change", loc="left", fontsize=9)
    ax.legend(frameon=False, fontsize=8)
    for a in axes:
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(rx.EXT / "figures/final/fig_final_exp2_exp6.png", dpi=200)
    plt.close(fig)


def main():
    m = pd.concat([nba(), events(), exp2(), exp6()], ignore_index=True)
    m.to_csv(R / "final/master_research_table.csv", index=False)
    figure(m)
    L = ["# Master results table: all six experiments (generated)", "",
         "**Source:** generated by `code/master_results_table.py` from the saved result files. Full columns are in `results/final/master_research_table.csv`. Do not edit by hand.", "",
         "**How to read it:**",
         "- **Δ** = % change in forecasting error (RMSE of the target); **negative = improvement**.",
         "- **Misimi's results** (E2, E6) were converted from her \"gain\" convention by sign reversal (`results/misimi_standardized/`).",
         "- **Practical threshold:** ±0.5% RMSE, pre-specified for the NBA holdout only.", ""]
    for exp, d in m.groupby("experiment", sort=False):
        L += [f"## {exp} ({d.owner.iloc[0]})", "",
              "| Comparison | Target, horizon | Sample | Validation Δ | Δ [95% CI] | MAE Δ | Prob-RMSE Δ | p raw / adj | Status | Evidence level | Robustness and notes |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in d.itertuples():
            ci = "" if pd.isna(r.ci_low) else f" [{f(r.ci_low, 3 if abs(r.change_pct) < 0.1 else 2)}, {f(r.ci_high, 3 if abs(r.change_pct) < 0.1 else 2)}]"
            dd = 3 if abs(r.change_pct) < 0.1 else 2
            note = " ".join(x for x in [str(r.robustness or ""), str(r.notes or "")] if x and x != "nan").strip(" |")
            L.append(f"| {r.comparison} | {r.target}, {r.horizon} | {r.train_to_eval} | {f(r.val_change_pct)} | **{f(r.change_pct, dd)}**{ci} | "
                     f"{f(r.mae_change_pct)} | {f(r.prob_rmse_change_pct)} | {p(r.p_raw)} / {p(r.p_adjusted)} | {r.status} | {r.evidence_level} | {note} |")
        L.append("")
    (rx.EXT / "docs/master_results_table.md").write_text("\n".join(L))
    print(m.groupby(["experiment", "evidence_level"]).size().to_string())


if __name__ == "__main__":
    main()
