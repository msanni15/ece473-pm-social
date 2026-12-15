"""Consolidated final evidence table (reads saved results only; fits nothing, changes no test statistic).

Inputs : results/final/{master_final_results, sensitivity_results, placebo_tests, dependence_adjusted_primary,
         rv5_placebo_draws}.csv, results/final_allposts/master_final_results.csv, results/phase2/master_results.csv
Outputs: results/final/consolidated_results.csv  (one row per primary / reference / key secondary comparison)
         docs/final_consolidated_table.md        (generated compact view of the same rows)

The robust / fragile / exploratory label is a descriptive summary of checks that were all pre-specified
(sensitivities, date-cluster interval, validation direction, placebo) plus the post-hoc date/team Holm
conversion; it was defined after the test results were seen and is disclosed as such.
"""
import re

import numpy as np
import pandas as pd

import rx_common as rx

R = rx.EXT / "results"
NEG = 0.5  # pre-specified practical threshold, % RMSE

MARKET, GAME = "MARKET (9)", "GAME (6)"
MODELS = {
    "M0": "M0 no change (forecast 0)",
    "M2": f"M2 = {MARKET} + {GAME} [15]",
    "M3": f"M3 = M2 + ACT (8) [23]",
    "M3+CONTENT": "M3 + CONTENT (15) [38]",
    "M3+NOVEL": "M3 + NOVEL (2) [25]",
    "M3+CONTENT+CRED": "M3 + CONTENT (15) + CRED (3) [41]",
    "M3+TIMING": "M3 + TIMING (8) [31]",
    "M2+ALL": "M2 + ALL (45) [60]",
    "T0": "T0 training mean",
    "A1": "A1 = TRADE_A1 (10) [10]",
    "A2": "A2 = A1 + 6 game-state (TRADE_A2) [16]",
    "A2+ACT": "A2 + ACT (8) [24]",
    "A2+ACT+CONTENT": "A2 + ACT (8) + CONTENT (15) [39]",
    "A2+ACT+TIMING": "A2 + ACT + TIMING (8) [32]",
    "A2+ALL": "A2 + ALL (45) [61]",
}


def parse(comp):
    """'R1: M2 vs no change' -> ('M0', 'M2'); 'A2+ACT+TIMING vs A2+ACT' -> ('A2+ACT', 'A2+ACT+TIMING')."""
    c = re.sub(r"^R\d: ", "", comp).replace(" (original activity)", "")
    aug, ref = [s.strip() for s in c.split(" vs ")]
    ref = {"no change": "M0", "training mean": "T0"}.get(ref, ref)
    return MODELS.get(ref, ref), MODELS.get(aug, aug)


def norm(s):
    s = re.sub(r"^R\d: ", "", s)
    s = s.replace(" (novel vs repeated)", "").replace(" (credible vs fan)", "").replace("periods]", "minutes]")
    s = s.replace("M3 (original activity) vs M2", "M3 (activity) vs M2").replace("A1 vs training mean", "A1 market history vs training mean")
    return s.replace("A2 vs A1", "A2 (+ game state) vs A1")


def cat(lo, hi):
    """Interval-based category used for every sensitivity and the date-cluster interval."""
    if hi < 0:
        return "improves"
    if lo > 0:
        return "worse"
    return "negligible" if (lo >= -NEG and hi <= NEG) else "inconclusive"


def main():
    t = pd.read_csv(R / "final/master_final_results.csv")
    key = (t.hypothesis == "primary") | t.comparison.str.startswith(("R1", "R2", "R7")) | \
          ((t.hypothesis == "secondary") & ((t.p_bh_secondary < 0.05) | (t.rmse_ci_high < 0)))
    t = t[key].copy()
    t["key"] = t.comparison.map(norm) + " | " + t.target + " | " + t.horizon.astype(str)
    t["role"] = np.select([t.hypothesis.eq("primary"), t.comparison.str.startswith(("R1", "R2", "R7"))],
                          ["primary", "reference"], "secondary (exploratory)")
    t[["reference_model", "augmented_model"]] = t.comparison.map(parse).tolist()

    # validation (Phase 2: 62 development -> 87 validation games)
    v = pd.read_csv(R / "phase2/master_results.csv")
    v["key"] = v.comparison.map(norm) + " | " + v.target + " | " + v.horizon.astype(str)
    v = v.drop_duplicates("key").set_index("key")
    vmap = {"rmse_change_pct": "val_rmse_change_pct", "rmse_ci_low": "val_rmse_ci_low", "rmse_ci_high": "val_rmse_ci_high",
            "mae_change_pct": "val_mae_change_pct", "prob_rmse_change_pct": "val_prob_rmse_change_pct",
            "p_signflip_rmse": "val_p_raw", "p_holm_primary": "val_p_holm", "p_bh_secondary": "val_p_bh", "status": "val_status"}
    for a, b in vmap.items():
        t[b] = t.key.map(v[a]) if a in v else np.nan

    # sensitivities (interval-based classification; Holm p only exists for the all-posts rerun)
    s = pd.read_csv(R / "final/sensitivity_results.csv")
    s["comparison"] = s.comparison.replace({"M3 vs M2": "R2: M3 (original activity) vs M2", "M2 vs M0": "R1: M2 vs no change"})
    a = pd.read_csv(R / "final_allposts/master_final_results.csv").assign(subset="allposts")
    s = pd.concat([s, a[a.comparison.isin(t.comparison)]])
    s["key"] = s.comparison.map(norm) + " | " + s.target + " | " + s.horizon.astype(str)
    for sub, tag in [("core110_eligible", "core110"), ("exclude_espn_flagged", "espn_excl"), ("OLS", "ols"), ("allposts", "allposts")]:
        d = s[s.subset == sub].drop_duplicates("key").set_index("key")
        for c in ["rmse_change_pct", "rmse_ci_low", "rmse_ci_high"]:
            t[f"{tag}_{c}"] = t.key.map(d[c])

    # dependence: pre-specified SE ratios + date-cluster interval; post-hoc Holm conversion for primaries
    dep = pd.read_csv(R / "final/dependence_adjusted_primary.csv")
    dep["key"] = dep.comparison.map(norm) + " | " + dep.target + " | " + dep.horizon.astype(str)
    dep = dep.set_index("key")
    for c in ["p_same_date_holm", "p_shared_team_holm", "p_date_or_team_holm"]:
        t[f"posthoc_{c}"] = t.key.map(dep[c])

    # placebo (pre-specified pairs only)
    pl = pd.read_csv(R / "final/placebo_tests.csv")
    pmap = {("TIMING", "y1"): ("M3+TIMING vs M3", "logodds_change", 1), ("TIMING", "y5"): ("M3+TIMING vs M3", "logodds_change", 5),
            ("CONTENT", "y1"): ("M3+CONTENT vs M3", "logodds_change", 1), ("CONTENT", "y5"): ("M3+CONTENT vs M3", "logodds_change", 5),
            ("ACT", "y1"): ("R2: M3 (original activity) vs M2", "logodds_change", 1),
            ("ACT", "y5"): ("R2: M3 (original activity) vs M2", "logodds_change", 5),
            ("ACT+CONTENT", "vol5"): ("A2+ACT+CONTENT vs A2", "vol5", 5), ("ACT+CONTENT", "rv5"): ("A2+ACT+CONTENT vs A2", "rv5", 5)}
    pl["key"] = [norm(pmap[(g, y)][0]) + " | " + pmap[(g, y)][1] + " | " + str(pmap[(g, y)][2]) for g, y in zip(pl.group, pl.target)]
    pl = pl.set_index("key")
    for src, dst in [("placebo_mean", "placebo_mean"), ("placebo_q025", "placebo_q025"), ("placebo_q975", "placebo_q975"),
                     ("p_placebo_le_actual", "placebo_p_le_actual"), ("n_placebo", "placebo_n")]:
        t[dst] = t.key.map(pl[src])
    draws = pd.read_csv(R / "final/rv5_placebo_draws.csv")
    rv = t.comparison.eq("A2+ACT+CONTENT vs A2") & t.target.eq("rv5")
    t.loc[rv, "placebo_min"], t.loc[rv, "placebo_max"] = draws.placebo_rmse_change_pct.min(), draws.placebo_rmse_change_pct.max()
    t["practical_threshold_pct"] = NEG

    # verdicts: user-facing three-way status + detail
    t["status"] = np.select(
        [t.verdict.str.startswith("supported"), t.verdict.str.startswith("significantly worse"),
         t.verdict.str.contains("negligible"), t.verdict.str.startswith("inconclusive")],
        ["supported", "unsupported (significantly worse)", "unsupported (negligible effect)", "inconclusive"], "n/a")
    t.loc[t.role != "primary", "status"] = np.where(t.loc[t.role != "primary", "rmse_ci_high"] < 0, "improves (interval < 0)",
                                           np.where(t.loc[t.role != "primary", "rmse_ci_low"] > 0, "worse (interval > 0)",
                                           np.where((t.loc[t.role != "primary", "rmse_ci_low"] >= -NEG) & (t.loc[t.role != "primary", "rmse_ci_high"] <= NEG),
                                                    "negligible", "inconclusive")))
    t.loc[(t.role == "reference") & t.verdict.str.contains("worse"), "status"] = "worse (Holm p < .05)"

    # robustness labels (descriptive; defined after the results were seen)
    #  robustness: does the substantive conclusion survive every check?
    #    supported rows -> 'robust' only if every sensitivity, the date-cluster interval, the date/team Holm
    #                      conversion, validation and the placebo all agree; otherwise 'fragile'
    #    other primary/R2 rows -> conclusion is "no improvement": 'robust' if no check shows an improvement
    #  category_stability: does the exact interval category (worse / negligible / inconclusive) stay the same?
    def checks(r):
        if r.role == "secondary (exploratory)":
            return "exploratory", "", ""
        if r.role == "reference" and not r.comparison.startswith("R2"):
            return "reference", "", ""
        main = cat(r.rmse_ci_low, r.rmse_ci_high)
        alt = {tag: cat(r[f"{tag}_rmse_ci_low"], r[f"{tag}_rmse_ci_high"])
               for tag in ["core110", "espn_excl", "ols", "allposts"] if pd.notna(r[f"{tag}_rmse_ci_low"])}
        alt["date-cluster"] = cat(r.date_ci_low, r.date_ci_high)
        varies = [f"{k}: {v}" for k, v in alt.items() if v != main]
        sig = []
        if main in ("improves", "worse"):
            for c, lab in [("posthoc_p_shared_team_holm", "shared-team Holm p"), ("posthoc_p_date_or_team_holm", "date-or-team Holm p")]:
                if pd.notna(r[c]) and r[c] >= 0.05:
                    sig.append(f"{lab} {r[c]:.3f}")
            if pd.notna(r.val_rmse_change_pct) and np.sign(r.val_rmse_change_pct) != np.sign(r.rmse_change_pct):
                sig.append(f"validation opposite sign ({r.val_rmse_change_pct:+.2f})")
            elif pd.notna(r.val_rmse_ci_low) and not ((r.val_rmse_ci_high < 0) if main == "improves" else (r.val_rmse_ci_low > 0)):
                sig.append(f"validation interval includes 0 ({r.val_rmse_change_pct:+.2f})")
        if main == "improves":
            fails = varies + sig + ([f"placebo p {r.placebo_p_le_actual:.3f}"] if r.placebo_p_le_actual >= 0.05 else [])
            return ("robust" if not fails else "fragile"), "; ".join(fails), "stable" if not varies else "varies: " + "; ".join(varies)
        better = [k for k, v in alt.items() if v == "improves"]
        rob = "robust (no check shows an improvement)" if not better else "fragile (improvement in: " + ", ".join(better) + ")"
        stab = ("stable" if not varies else "varies: " + "; ".join(varies)) + \
               ("" if not sig else (" | significance caveats: " + "; ".join(sig)))
        return rob, "", stab

    lab = t.apply(checks, axis=1, result_type="expand")
    t["robustness"], t["robustness_checks_failed"], t["category_stability"] = lab[0], lab[1], lab[2]
    t["notes"] = ""
    r1 = t.comparison.str.startswith("R1") & (t.prob_rmse_ci_low > 0)
    t.loc[r1, "notes"] = "improves on log-odds RMSE only; probability-scale RMSE is worse at this horizon"
    t.loc[rv, "notes"] = ("suggestive, not replicated: validation +0.02%; point estimate inside the 0.5% practical threshold; "
                          "Holm p 0.12-0.18 if games sharing a team/date are allowed to correlate; see docs/final_volatility_finding.md")

    cols = ["experiment", "role", "holm_family", "comparison", "reference_model", "augmented_model", "target", "horizon",
            "val_rmse_change_pct", "val_rmse_ci_low", "val_rmse_ci_high", "val_mae_change_pct", "val_prob_rmse_change_pct",
            "val_p_raw", "val_p_holm", "val_p_bh", "val_status",
            "n_games", "n_rows", "rmse_ref", "rmse_model", "rmse_change_pct", "rmse_ci_low", "rmse_ci_high",
            "mae_ref", "mae_model", "mae_change_pct", "mae_ci_low", "mae_ci_high",
            "prob_rmse_ref", "prob_rmse_model", "prob_rmse_change_pct", "prob_rmse_ci_low", "prob_rmse_ci_high", "prob_mae_change_pct",
            "games_improved", "p_signflip_rmse", "p_holm", "p_bh_secondary", "practical_threshold_pct",
            "date_ci_low", "date_ci_high", "se_ratio_same_date", "se_ratio_shared_team", "se_ratio_date_or_team",
            "posthoc_p_same_date_holm", "posthoc_p_shared_team_holm", "posthoc_p_date_or_team_holm",
            "core110_rmse_change_pct", "core110_rmse_ci_low", "core110_rmse_ci_high",
            "espn_excl_rmse_change_pct", "espn_excl_rmse_ci_low", "espn_excl_rmse_ci_high",
            "ols_rmse_change_pct", "ols_rmse_ci_low", "ols_rmse_ci_high",
            "allposts_rmse_change_pct", "allposts_rmse_ci_low", "allposts_rmse_ci_high",
            "placebo_mean", "placebo_q025", "placebo_q975", "placebo_min", "placebo_max", "placebo_p_le_actual", "placebo_n",
            "verdict", "status", "robustness", "robustness_checks_failed", "category_stability", "notes"]
    order = {"primary": 0, "reference": 1, "secondary (exploratory)": 2}
    t = t.sort_values(["role", "experiment", "target", "horizon"], key=lambda s: s.map(order) if s.name == "role" else s)
    t[cols].to_csv(R / "final/consolidated_results.csv", index=False)
    write_md(t[cols])
    print(t[["comparison", "target", "horizon", "status", "robustness", "robustness_checks_failed", "category_stability"]].to_string(index=False))


def f(x, d=2, sign=True):
    return "—" if pd.isna(x) else (f"{x:+.{d}f}" if sign else f"{x:.{d}f}")


def p(x):
    return "—" if pd.isna(x) else ("<0.001" if x < 0.001 else f"{x:.3f}")


def write_md(t):
    L = ["# Consolidated final results table (generated)", "",
         "**Source:** generated by `code/final_consolidated_table.py` from `results/final/consolidated_results.csv`. That CSV has every column, including absolute errors, probability-scale MAE, games improved and the separate sensitivity intervals. Do not edit this file by hand.", "",
         "**How to read it:**",
         "- **Δ** = % change in RMSE of the target (augmented vs reference); negative = better.",
         "- **Intervals:** 95% paired whole-game bootstrap.",
         "- **p:** game-level sign-flip; Holm within the family (secondary rows: BH).",
         "- **Practical threshold:** ±0.5% RMSE (pre-specified).",
         "- **Val:** Phase 2 validation (62 → 87 games). **Test:** final holdout (149 → 202 games).",
         "- **Dep. Holm p:** post-hoc conversion of the pre-specified date/team SE ratios: shared-team / date-or-team.",
         "- **Robustness** (defined after the results were seen; descriptive only). The checks are the four pre-specified sensitivities (core-110, ESPN-flagged excluded, OLS, all retrieved posts) and the date-cluster interval.",
         "  - **Supported result:** *robust* only if every check agrees, the result survives the date/team Holm conversion, the validation interval excluded 0 in the same direction, and the placebo p < 0.05. Otherwise *fragile*, with the failed checks listed.",
         "  - **Unsupported or inconclusive result:** the conclusion is \"no improvement\". It is *robust* when no check shows an interval below 0.",
         "  - **Category:** whether the exact category (worse / negligible / inconclusive) is the same in every check.", ""]
    for role, title in [("primary", "Primary hypotheses"), ("reference", "Reference comparisons"),
                        ("secondary (exploratory)", "Secondary comparisons with an interval below 0 or BH p < 0.05 (exploratory)")]:
        d = t[t.role == role]
        L += [f"## {title}", "",
              "| Comparison | Reference → augmented | Target, h | Val Δ [CI] (Holm p) | Test Δ [CI] | Test MAE Δ | Test prob-RMSE Δ | p raw / adj | Dep. Holm p | Placebo mean [2.5, 97.5] (p) | Status | Robustness |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in d.itertuples():
            vp = r.val_p_holm if role == "primary" else r.val_p_bh
            adj = r.p_holm if role != "secondary (exploratory)" else r.p_bh_secondary
            dep = "—" if pd.isna(r.posthoc_p_shared_team_holm) else f"{p(r.posthoc_p_shared_team_holm)} / {p(r.posthoc_p_date_or_team_holm)}"
            plc = "—" if pd.isna(r.placebo_mean) else (f"{f(r.placebo_mean, 3)} [{f(r.placebo_q025, 3)}, {f(r.placebo_q975, 3)}] "
                                                         f"({round(r.placebo_p_le_actual * r.placebo_n)}/{int(r.placebo_n)} placebos ≤ actual)")
            tgt = ("price" if r.target == "logodds_change" else r.target) + f", {r.horizon}m"
            rob = r.robustness + (f": {r.robustness_checks_failed}" if r.robustness_checks_failed else "")
            if r.category_stability and r.category_stability != "stable":
                rob += f"<br>category {r.category_stability}"
            if r.notes:
                rob += f"<br>*{r.notes}*"
            L.append(f"| {r.comparison} | {r.reference_model} → {r.augmented_model} | {tgt} | "
                     f"{f(r.val_rmse_change_pct)} [{f(r.val_rmse_ci_low)}, {f(r.val_rmse_ci_high)}] ({p(vp)}) | "
                     f"**{f(r.rmse_change_pct)}** [{f(r.rmse_ci_low)}, {f(r.rmse_ci_high)}] | {f(r.mae_change_pct)} | "
                     f"{f(r.prob_rmse_change_pct)} | {p(r.p_signflip_rmse)} / {p(adj)} | {dep} | {plc} | {r.status} | {rob} |")
        L.append("")
    (rx.EXT / "docs/final_consolidated_table.md").write_text("\n".join(L))


if __name__ == "__main__":
    main()
