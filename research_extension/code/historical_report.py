"""Tables and figures for the historical replication (reads saved results only; fits nothing).

Outputs: results/historical/{comparison_66_351_historical.csv, conditional_summary.csv, primary_summary.csv}
         docs/historical/historical_tables.md (generated)
         figures/historical/{fig_hist_funnel, fig_hist_primary_vs_holdout, fig_hist_attention, fig_hist_periods}.png
"""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import rx_common as rx

R, HR = rx.EXT / "results", rx.EXT / "results/historical"
F, D = rx.EXT / "figures/historical", rx.EXT / "docs/historical"
NAVY, ORANGE, GRAY, TEAL, INK = "#2E3770", "#C8691C", "#8A8A8A", "#3B8EA5", "#222222"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
KEYS = [("R1: M2 vs no change", "logodds_change"), ("R2: M3 (original activity) vs M2", "logodds_change"),
        ("M3+CONTENT vs M3", "logodds_change"), ("M3+NOVEL vs M3", "logodds_change"),
        ("M3+CONTENT+CRED vs M3+CONTENT", "logodds_change"), ("M3+TIMING vs M3", "logodds_change"), ("M2+ALL vs M2", "logodds_change")]
TRADE = ["vol5", "ntr5", "rv5", "flow5"]


def f(x, d=3):
    return "—" if pd.isna(x) else f"{x:+.{d}f}".replace("-", "−")


def ci(r, d=3, pre=""):
    return "—" if pd.isna(r.get(pre + "rmse_change_pct", np.nan)) else \
        f"{f(r[pre + 'rmse_change_pct'], d)} [{f(r[pre + 'rmse_ci_low'], d)}, {f(r[pre + 'rmse_ci_high'], d)}]"


def comparison(m):
    """66-game (published, original definitions), 351 validation, 202-game holdout, P6 re-evaluation, historical pool."""
    o66 = pd.read_csv(rx.EXT / "reproduction/original_outputs/final_replication/heldout_comparisons.csv")
    o66 = o66[(o66.estimator == "ridge") & (o66.timing == "pilot_sort_time")]
    val = pd.read_csv(R / "phase2/master_results.csv")
    tst = pd.read_csv(R / "final/master_final_results.csv")
    rows = []
    for comp, tg in [(c, t) for c, t in KEYS] + [("A2+ACT+CONTENT vs A2", t) for t in TRADE]:
        for h in ([1, 5, 15] if tg == "logodds_change" else [5]):
            row = {"comparison": comp, "target": tg, "horizon": h}
            if tg == "logodds_change" and comp.startswith(("R1", "R2")) and h in (1, 5):
                q = o66[(o66.task == "signed_price") & (o66.horizon_min == h) &
                        (o66.model == ("market" if comp.startswith("R1") else "market_social"))].iloc[0]
                row.update(s66=q.rmse_change_pct, s66_lo=q.game_bootstrap_low_pct, s66_hi=q.game_bootstrap_high_pct,
                           s66_note="published 66-game study (34 held-out games; original queries, timestamps and prices)")
            if tg == "vol5":
                q = o66[(o66.task == "log_volume") & (o66.horizon_min == 5) & (o66.model == "market_social")].iloc[0]
                row.update(s66=q.rmse_change_pct, s66_lo=q.game_bootstrap_low_pct, s66_hi=q.game_bootstrap_high_pct,
                           s66_note="published 66-game study: 5-min log volume, market + original activity vs market")
            vv = val[(val.comparison.str.replace(r"^R\d: ", "", regex=True).str.replace(" (original activity)", "", regex=False)
                      == comp.split(": ")[-1].replace(" (original activity)", "")) & (val.target == tg) & (val.horizon == h)]
            if len(vv):
                row.update(val351=vv.rmse_change_pct.iloc[0], val351_lo=vv.rmse_ci_low.iloc[0], val351_hi=vv.rmse_ci_high.iloc[0])
            tt = tst[(tst.comparison == comp) & (tst.target == tg) & (tst.horizon == h)]
            if len(tt):
                row.update(test202=tt.rmse_change_pct.iloc[0], test202_lo=tt.rmse_ci_low.iloc[0], test202_hi=tt.rmse_ci_high.iloc[0],
                           test202_verdict=tt.verdict.iloc[0])
            for sub, k in [("P6_previously_evaluated", "p6"), ("historical_pool", "hist")]:
                # subset rows label reference comparisons without the "R2: ... (original activity)" prefix/suffix
                norm = lambda s: s.str.replace(r"^R\d: ", "", regex=True).str.replace(" (original activity)", "", regex=False)
                hh = m[(norm(m.comparison) == norm(pd.Series([comp])).iloc[0]) & (m.target == tg) & (m.horizon == h) & (m.subset == sub)]
                if len(hh):
                    r = hh.iloc[0]
                    row.update({k: r.rmse_change_pct, f"{k}_lo": r.rmse_ci_low, f"{k}_hi": r.rmse_ci_high, f"{k}_games": r.n_games})
                    if k == "hist":
                        row.update(hist_p_holm=r.p_holm, hist_verdict=r.verdict, hist_mae=r.mae_change_pct,
                                   hist_prob=r.get("prob_rmse_change_pct", np.nan))
            rows.append(row)
    return pd.DataFrame(rows)


def fig_funnel():
    e = pd.read_csv(HR / "eligibility_summary.csv").set_index("period")
    cols = ["candidates", "market_collected", "eligible_market", "eligible_social", "eligible_trading"]
    lab = ["valid candidates", "market collected", "E1-E3 (market sample)", "E1-E4 (full social sample)", "trading sample"]
    fig, ax = plt.subplots(figsize=(10, 4))
    x = np.arange(len(e))
    for i, (c, l) in enumerate(zip(cols, lab)):
        ax.bar(x + (i - 2) * 0.16, e[c], width=0.15, label=l, color=[GRAY, "#B0B0B0", TEAL, NAVY, ORANGE][i])
    ax.set_xticks(x, e.index, fontsize=8)
    ax.set_ylabel("Games")
    ax.set_title("Historical games by period and eligibility stage (frozen rules E1-E4)", loc="left")
    ax.legend(frameon=False, fontsize=7.5, ncol=3)
    fig.tight_layout()
    fig.savefig(F / "fig_hist_funnel.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def fig_primary(c):
    d = c.dropna(subset=["hist"]).copy()
    d["lab"] = d.comparison.str.replace(r"^R\d: ", "", regex=True) + "  [" + d.target.str.replace("logodds_change", "price") + ", " + d.horizon.astype(str) + "m]"
    y = np.arange(len(d))[::-1]
    fig, ax = plt.subplots(figsize=(10, 8))
    ax.axvline(0, color=GRAY, lw=1)
    for off, k, col, name in [(0.18, "test202", GRAY, "202-game holdout (2026-27)"), (-0.18, "hist", NAVY, "historical forward-chaining pool")]:
        ok = d[k].notna().to_numpy()
        ax.hlines(y[ok] + off, d[f"{k}_lo"][ok], d[f"{k}_hi"][ok], color=col, lw=2 if k == "hist" else 1.3, label=name)
        ax.scatter(d[k][ok], y[ok] + off, color=col, s=16, zorder=3)
    ax.set_yticks(y, d.lab, fontsize=7.5)
    ax.set_xlabel("Change in RMSE (%), 95% whole-game interval (negative = the added features improve forecasts)")
    ax.set_title("Primary and reference comparisons: 202-game holdout vs historical replication", loc="left")
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    fig.tight_layout()
    fig.savefig(F / "fig_hist_primary_vs_holdout.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def fig_attention(m):
    subs = ["historical_pool", "social_active (>=1 post)", ">= 5 posts", ">= 10 posts", ">= 25 posts", ">= 50 posts"]
    sel = [("R2: M3 (original activity) vs M2", "logodds_change", 1), ("M3+CONTENT vs M3", "logodds_change", 1),
           ("M2+ALL vs M2", "logodds_change", 1), ("A2+ACT+CONTENT vs A2", "rv5", 5)]
    fig, axes = plt.subplots(1, len(sel), figsize=(14, 3.8), sharey=False)
    for ax, (comp, tg, h) in zip(axes, sel):
        rows = []
        for i, s in enumerate(subs):
            r = m[(m.comparison.isin([comp, comp.split(": ")[-1].replace(" (original activity)", "")])) & (m.target == tg) & (m.horizon == h) & (m.subset == s)]
            if len(r):
                rows.append((i, r.iloc[0]))
        ax.axhline(0, color=GRAY, lw=1)
        for i, r in rows:
            col = NAVY if r.rmse_ci_high < 0 else ORANGE if r.rmse_ci_low > 0 else GRAY
            ax.vlines(i, r.rmse_ci_low, r.rmse_ci_high, color=col, lw=2)
            ax.scatter(i, r.rmse_change_pct, color=col, s=18, zorder=3)
            ax.text(i, r.rmse_ci_high, f"{int(r.n_games)}", ha="center", va="bottom", fontsize=6.5, color=INK)
        ax.set_xticks(range(len(subs)), ["all", ">=1", ">=5", ">=10", ">=25", ">=50"])
        ax.set_title(f"{comp.split(': ')[-1].replace(' (original activity)', '')}\n[{tg.replace('logodds_change', 'price')}, {h}m]", fontsize=8, loc="left")
        ax.set_xlabel("Games with at least N relevant in-game posts")
    axes[0].set_ylabel("Change in RMSE (%), 95% interval")
    fig.suptitle("Conditional analyses by game-level Bluesky attention (retrospective; numbers = games). "
                 "Orange = interval above 0 (worse), navy = below 0 (better), gray = includes 0", x=0.01, ha="left", fontsize=9)
    fig.tight_layout()
    fig.savefig(F / "fig_hist_attention.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def fig_periods(m):
    per = sorted(s for s in m.subset.unique() if s.startswith("period: ")) + ["P6_previously_evaluated"]
    sel = [("R2: M3 (original activity) vs M2", "logodds_change", 1), ("M3+CONTENT vs M3", "logodds_change", 1),
           ("M2+ALL vs M2", "logodds_change", 1), ("A2+ACT+CONTENT vs A2", "rv5", 5)]
    fig, axes = plt.subplots(1, len(sel), figsize=(14, 3.8))
    for ax, (comp, tg, h) in zip(axes, sel):
        ax.axhline(0, color=GRAY, lw=1)
        for i, s in enumerate(per):
            r = m[(m.comparison.isin([comp, comp.split(": ")[-1].replace(" (original activity)", "")])) & (m.target == tg) & (m.horizon == h) & (m.subset == s)]
            if not len(r):
                continue
            r = r.iloc[0]
            col = NAVY if r.rmse_ci_high < 0 else ORANGE if r.rmse_ci_low > 0 else GRAY
            ax.vlines(i, r.rmse_ci_low, r.rmse_ci_high, color=col, lw=2)
            ax.scatter(i, r.rmse_change_pct, color=col, s=18, zorder=3)
        ax.set_xticks(range(len(per)), [s.replace("period: ", "").replace("P6_previously_evaluated", "2026-27 (prev. eval.)") for s in per], rotation=35, ha="right", fontsize=7)
        ax.set_title(f"{comp.split(': ')[-1].replace(' (original activity)', '')} [{tg.replace('logodds_change', 'price')}, {h}m]", fontsize=8, loc="left")
    axes[0].set_ylabel("Change in RMSE (%), 95% interval")
    fig.suptitle("By season and phase (forward-chained; 2026-27 = previously evaluated games). "
                 "Orange = interval above 0 (worse), navy = below 0 (better), gray = includes 0", x=0.01, ha="left", fontsize=9)
    fig.tight_layout()
    fig.savefig(F / "fig_hist_periods.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def findings(m):
    """Significant historical-pool primary/reference results (Holm p < .05) plus the priority replications, with the
    robustness checks fixed in the log before any result was seen."""
    dep = pd.read_csv(HR / "dependence_adjusted_primary.csv") if (HR / "dependence_adjusted_primary.csv").exists() else pd.DataFrame()
    plac = pd.concat([pd.read_csv(x) for x in HR.glob("placebo_*_*.csv")], ignore_index=True) if list(HR.glob("placebo_*_*.csv")) else pd.DataFrame()
    pm = {("rv5", "ACT+CONTENT"): ("A2+ACT+CONTENT vs A2", "rv5", 5), ("vol5", "ACT+CONTENT"): ("A2+ACT+CONTENT vs A2", "vol5", 5),
          ("y1", "TIMING"): ("M3+TIMING vs M3", "logodds_change", 1), ("y1", "CONTENT"): ("M3+CONTENT vs M3", "logodds_change", 1),
          ("y1", "ACT"): ("R2: M3 (original activity) vs M2", "logodds_change", 1), ("y5", "TIMING"): ("M3+TIMING vs M3", "logodds_change", 5),
          ("y5", "CONTENT"): ("M3+CONTENT vs M3", "logodds_change", 5), ("y5", "ACT"): ("R2: M3 (original activity) vs M2", "logodds_change", 5)}
    # logged definition: historical-pool primary/reference results with Holm p < .05 (R7 rows carry no Holm p, so they
    # drop out here), plus the rv5 primary as the first-priority replication regardless of significance
    base = m[(m.subset == "historical_pool") & m.hypothesis.isin(["primary", "reference"])]
    sig = base[base.p_holm < .05]
    pri = base[(base.target == "rv5") & (base.hypothesis == "primary")]
    rows = []
    for r in pd.concat([sig, pri]).drop_duplicates(["comparison", "target", "horizon"]).itertuples():
        direction = np.sign(r.rmse_change_pct)
        short = r.comparison.split(": ")[-1].replace(" (original activity)", "")
        same = lambda lo, hi: (hi < 0) if direction < 0 else (lo > 0)
        o = m[(m.subset == "OLS") & (m.comparison.str.split(": ").str[-1].str.replace(" (original activity)", "", regex=False) == short) & (m.target == r.target) & (m.horizon == r.horizon)]
        checks = {"OLS": bool(len(o) and same(o.rmse_ci_low.iloc[0], o.rmse_ci_high.iloc[0])) if len(o) else None,
                  "date_cluster": bool(same(r.date_ci_low, r.date_ci_high))}
        d = dep[(dep.comparison == r.comparison) & (dep.target == r.target) & (dep.horizon == r.horizon)] if len(dep) else dep
        checks["team_and_date_dependence"] = bool(len(d) and d.p_shared_team_holm.iloc[0] < .05 and d.p_date_or_team_holm.iloc[0] < .05) if len(d) else None
        key = next((k for k, v in pm.items() if v == (r.comparison, r.target, r.horizon)), None)
        pl = plac[(plac.target == key[0]) & (plac.group == key[1])] if (key and len(plac)) else pd.DataFrame()
        checks["placebo"] = ("n/a (worse)" if direction > 0 else "n/a (no social features)" if key is None
                             else bool(pl.p_placebo_le_actual.iloc[0] < .05) if len(pl) else None)
        per = m[m.subset.str.startswith("period: ") & (m.comparison.str.split(": ").str[-1].str.replace(" (original activity)", "", regex=False) == short) & (m.target == r.target) & (m.horizon == r.horizon)]
        checks["same_sign_all_periods"] = bool((np.sign(per.rmse_change_pct) == direction).all()) if len(per) else None
        p6 = m[(m.subset == "P6_previously_evaluated") & (m.comparison.str.split(": ").str[-1].str.replace(" (original activity)", "", regex=False) == short) & (m.target == r.target) & (m.horizon == r.horizon)]
        checks["same_sign_2026_27"] = bool(np.sign(p6.rmse_change_pct.iloc[0]) == direction) if len(p6) else None
        # 'every applicable check passes': True/False checks are judged; None = not computed for this comparison
        # (listed, never counted as a pass); strings = not applicable by definition
        applicable = [v for v in checks.values() if isinstance(v, bool)]
        missing = [k for k, v in checks.items() if v is None]
        rows.append({"comparison": r.comparison, "target": r.target, "horizon": r.horizon, "n_games": int(r.n_games), "n_rows": int(r.n_rows),
                     "change_pct": r.rmse_change_pct, "ci_low": r.rmse_ci_low, "ci_high": r.rmse_ci_high, "p_raw": r.p_signflip_rmse,
                     "p_holm": r.p_holm, "significant_holm": bool(r.p_holm < .05), "verdict": r.verdict,
                     **{f"check_{k}": v for k, v in checks.items()},
                     "checks_passed": f"{sum(applicable)}/{len(applicable)}", "checks_not_computed": ", ".join(missing),
                     "survives_robustness": ("no (not Holm-significant)" if not r.p_holm < .05 else "no" if not all(applicable)
                                             else f"not fully assessed ({len(missing)} checks not computed)" if missing else "yes"),
                     "placebo_p": float(pl.p_placebo_le_actual.iloc[0]) if len(pl) else np.nan})
    out = pd.DataFrame(rows)
    out.to_csv(HR / "significant_findings.csv", index=False)
    return out


def main():
    F.mkdir(parents=True, exist_ok=True)
    D.mkdir(parents=True, exist_ok=True)
    m = pd.read_csv(HR / "master_historical_results.csv")
    c = comparison(m)
    c.to_csv(HR / "comparison_66_351_historical.csv", index=False)
    prim = m[m.hypothesis.isin(["primary", "reference"]) & (m.subset == "historical_pool")]
    prim.to_csv(HR / "primary_summary.csv", index=False)
    cond = m[m.hypothesis.isin(["conditional", "previously_evaluated"]) | (m.subset == "OLS")]
    cond.to_csv(HR / "conditional_summary.csv", index=False)
    fig_funnel(); fig_primary(c); fig_attention(m); fig_periods(m)
    sf = findings(m)
    L = ["# Historical replication: generated tables", "", "Generated by `code/historical_report.py` from `results/historical/`. Δ = % change in RMSE, negative = improvement; 95% whole-game intervals.", ""]
    L += ["## Comparison across studies", "", "| Comparison | Target, h | 66-game (published) | 351 validation | 202-game holdout | 2026-27 re-evaluated (not unseen) | **Historical pool** | Holm p | Verdict (historical) |", "|---|---|---|---|---|---|---|---|---|"]
    for r in c.to_dict("records"):
        g = lambda k: "—" if pd.isna(r.get(k, np.nan)) else f"{f(r[k])} [{f(r[k + '_lo'])}, {f(r[k + '_hi'])}]"
        ph_ = r.get("hist_p_holm", np.nan)
        holm = "—" if pd.isna(ph_) else f"{ph_:.3f}"
        tgt = r["target"].replace("logodds_change", "price")
        L.append(f"| {r['comparison']} | {tgt}, {r['horizon']}m | {g('s66')} | {g('val351')} | {g('test202')} | {g('p6')} | "
                 f"**{g('hist')}** | {holm} | {r.get('hist_verdict', '—')} |")
    L += ["", "## Conditional and sensitivity analyses (exploratory; raw p)", "", "| Subset | Comparison | Target, h | Games | Δ [95% CI] | p raw |", "|---|---|---|---|---|---|"]
    for r in cond.sort_values(["subset", "target", "horizon"]).to_dict("records"):
        L.append(f"| {r['subset']} | {r['comparison']} | {r['target'].replace('logodds_change', 'price')}, {r['horizon']}m | {int(r['n_games'])} | {ci(r)} | {r['p_signflip_rmse']:.3f} |")
    L += ["", "## Significant findings and robustness (historical pool; definition logged before results)", "",
          "| Comparison | Target, h | Games | Δ [95% CI] | Holm p | Verdict | Checks passed | Not computed | Survives |", "|---|---|---|---|---|---|---|---|---|"]
    for r in sf.to_dict("records"):
        L.append(f"| {r['comparison']} | {r['target'].replace('logodds_change', 'price')}, {r['horizon']}m | {r['n_games']} | "
                 f"{f(r['change_pct'])} [{f(r['ci_low'])}, {f(r['ci_high'])}] | {r['p_holm']:.4f} | {r['verdict']} | {r['checks_passed']} | "
                 f"{r['checks_not_computed'] or '—'} | {r['survives_robustness']} |")
    (D / "historical_tables.md").write_text("\n".join(L) + "\n")
    print(c[["comparison", "target", "horizon", "s66", "val351", "test202", "p6", "hist", "hist_verdict"]].round(3).to_string(index=False))
    print(sf.drop(columns=["n_rows", "p_raw"]).round(4).to_string(index=False))


if __name__ == "__main__":
    main()
