"""Phase 2 experiments (1, 3, 4, 5, trading extension, combined/ablation): DEVELOPMENT -> VALIDATION only.

Frozen inputs: config/phase2_feature_spec.json, config/phase1_config.json, config/phase2_metrics_addendum.json.
Every comparison within a target/horizon uses the identical rows (all features of the largest model
observed). Ridge alpha = 1, training-only scaling, no tuning. Test games are never loaded for modelling.

Outputs: research_extension/results/phase2/master_results.csv (+ per-analysis CSVs)
"""
import json

import numpy as np
import pandas as pd
from scipy.special import expit

import rx_common as rx
import rx_framework as fw
from verify_inference import robust_se

OUT = rx.EXT / "results/phase2"
OUT.mkdir(parents=True, exist_ok=True)
G = json.loads((rx.EXT / "data/processed/social/feature_groups.json").read_text())
M2 = fw.MARKET + fw.GAME
M3 = M2 + G["ACT"]
ROWS = []


def load():
    p = pd.read_parquet(rx.EXT / "data/processed/social/minute_panel.parquet")
    p = p[p.split.isin(["development", "validation"])].copy()
    assert not (p.split == "test").any()
    return p


def meta_games(p):
    return p.drop_duplicates("slug").set_index("slug")[["game_date", "home", "away"]].rename(columns={"game_date": "game_date_local"})


def prob_frame(pr, models):
    q = pr.copy()
    for m in models:
        q[m] = expit(q.logit_p + q[m])
    q["y"] = expit(q.logit_p + q.y)
    return q


def record(pr, a, b, exp, comparison, htype, target, horizon, meta, dates, prob=True, extra=None):
    r = fw.compare(pr, a, b, dates)
    out = {"experiment": exp, "comparison": comparison, "hypothesis": htype, "target": target, "horizon": horizon,
           **{k: r[k] for k in ("n_rows", "n_games", "rmse_ref", "rmse_model", "rmse_change_pct", "rmse_ci_low",
                                "rmse_ci_high", "p_signflip_rmse", "mae_ref", "mae_model", "mae_change_pct",
                                "mae_ci_low", "mae_ci_high", "games_improved", "date_ci_low", "date_ci_high")}}
    if prob:
        q = prob_frame(pr, [a, b])
        rq = fw.compare(q, a, b)
        out.update(prob_rmse_change_pct=rq["rmse_change_pct"], prob_rmse_ci_low=rq["rmse_ci_low"],
                   prob_rmse_ci_high=rq["rmse_ci_high"], prob_mae_change_pct=rq["mae_change_pct"])
    if htype == "primary":
        gl = pd.DataFrame({"a": (pr[a] - pr.y) ** 2, "b": (pr[b] - pr.y) ** 2, "slug": pr.slug}).groupby("slug").sum()
        se = robust_se(gl, meta)
        out["se_ratio_date_or_team"] = se["same_date_or_shared_team"] / se["game_independent"]
    out.update(extra or {})
    ROWS.append(out)
    return out


def fit(rows, models, target):
    dev, val = rows[rows.split == "development"], rows[rows.split == "validation"]
    pr = fw.predict_models(dev, val, models, target)
    pr["logit_p"] = val.logit_p.to_numpy()
    pr["pts_now"] = (val.pts_home + val.pts_away + val.groupby("slug").pts_home.shift(1).fillna(0)
                     + val.groupby("slug").pts_away.shift(1).fillna(0)).to_numpy()
    pr["game_date"] = val.game_date.to_numpy()
    return pr


def price_experiments(p, meta, dates):
    allf = list(dict.fromkeys(M2 + G["ALL"]))
    for h in fw.HORIZONS:
        t = f"y{h}"
        rows = fw.model_rows(p, allf, [t])
        models = {"M0": None, "M2": M2, "M3": M3}
        # Experiment 1: content
        models["M3+CONTENT"] = M3 + G["CONTENT"]
        models["M2+CONTENT"] = M2 + G["CONTENT"]
        for g in ["SENT", "PRED", "AVAIL", "TACT", "BREAK", "OPIN", "REACT"]:
            models[f"M3+{g}"] = M3 + G[g]
        # Experiment 3: novelty
        for g in ["NOVEL", "REPEAT", "PUBLIC"]:
            models[f"M3+{g}"] = M3 + G[g]
        models["M3+NOVEL+REPEAT+PUBLIC"] = M3 + G["NOVEL"] + G["REPEAT"] + G["PUBLIC"]
        # Experiment 4: credibility
        models["M3+CONTENT+CRED"] = M3 + G["CONTENT"] + G["CRED"]
        for g in ["CRED", "FAN", "AUTO"]:
            models[f"M3+{g}"] = M3 + G[g]
        # Experiment 5: timing
        models["M3+TIMING"] = M3 + G["TIMING"]
        for g in ["RECENCY", "NONSCORE", "DECAY"]:
            models[f"M3+{g}"] = M3 + G[g]
        # Combined / ablation
        models["M2+ALL"] = M2 + G["ALL"]
        groups8 = ["ACT", "SENT", "PRED", "AVAIL", "TACT", "BREAK", "OPIN", "REACT", "NOVEL", "REPEAT", "PUBLIC",
                   "CRED", "FAN", "AUTO", "RECENCY", "NONSCORE", "DECAY"]
        for g in groups8:
            models[f"M2+{g}"] = M2 + G[g]
            models[f"ALL-{g}"] = M2 + [c for c in G["ALL"] if c not in G[g]]
        pr = fit(rows, models, t)
        pr.to_parquet(OUT / f"price_predictions_h{h}.parquet", index=False)
        R = lambda a, b, e, c, ht: record(pr, a, b, e, c, ht, "logodds_change", h, meta, dates)
        R("M3", "M2", "baseline", "M3 (activity) vs M2", "reference")
        R("M2", "M0", "baseline", "M2 vs no change", "reference")
        R("M3+CONTENT", "M3", "E1_content", "M3+CONTENT vs M3", "primary")
        R("M2+CONTENT", "M2", "E1_content", "M2+CONTENT vs M2", "secondary")
        for g in ["SENT", "PRED", "AVAIL", "TACT", "BREAK", "OPIN", "REACT"]:
            R(f"M3+{g}", "M3", "E1_content", f"M3+{g} vs M3", "secondary")
        R("M3+NOVEL", "M3", "E3_novelty", "M3+NOVEL vs M3", "primary")
        for g in ["REPEAT", "PUBLIC"]:
            R(f"M3+{g}", "M3", "E3_novelty", f"M3+{g} vs M3", "secondary")
        R("M3+NOVEL", "M3+REPEAT", "E3_novelty", "M3+NOVEL vs M3+REPEAT (novel vs repeated)", "secondary")
        R("M3+NOVEL+REPEAT+PUBLIC", "M3", "E3_novelty", "M3+NOVEL+REPEAT+PUBLIC vs M3", "secondary")
        R("M3+CONTENT+CRED", "M3+CONTENT", "E4_credibility", "M3+CONTENT+CRED vs M3+CONTENT", "primary")
        for g in ["CRED", "FAN", "AUTO"]:
            R(f"M3+{g}", "M3", "E4_credibility", f"M3+{g} vs M3", "secondary")
        R("M3+CRED", "M3+FAN", "E4_credibility", "M3+CRED vs M3+FAN (credible vs fan)", "secondary")
        R("M3+TIMING", "M3", "E5_timing", "M3+TIMING vs M3", "primary")
        for g in ["RECENCY", "NONSCORE", "DECAY"]:
            R(f"M3+{g}", "M3", "E5_timing", f"M3+{g} vs M3", "secondary")
        # Experiment 5: scoring vs non-scoring periods (validation rows split by points in t or t-1)
        for name, mask in [("scoring periods", pr.pts_now > 0), ("non-scoring periods", pr.pts_now == 0)]:
            sub = pr[mask]
            for a, b in [("M3", "M2"), ("M3+TIMING", "M3"), ("M3+CONTENT", "M3")]:
                record(sub, a, b, "E5_timing", f"{a} vs {b} [{name}]", "secondary", "logodds_change", h, meta, dates)
        R("M2+ALL", "M2", "E8_combined", "M2+ALL vs M2", "primary")
        for g in groups8:
            R(f"M2+{g}", "M2", "E8_combined", f"add-one: M2+{g} vs M2", "secondary")
            R("M2+ALL", f"ALL-{g}", "E8_combined", f"drop-one: ALL vs ALL-{g}", "secondary")
        # date-overlap sensitivity for the primary hypotheses: validation games on dates without development games
        dev_dates = set(rows[rows.split == "development"].game_date)
        sub = pr[~pr.game_date.isin(dev_dates)]
        for a, b, e in [("M3+CONTENT", "M3", "E1_content"), ("M3+NOVEL", "M3", "E3_novelty"),
                        ("M3+CONTENT+CRED", "M3+CONTENT", "E4_credibility"), ("M3+TIMING", "M3", "E5_timing"),
                        ("M2+ALL", "M2", "E8_combined")]:
            if sub.slug.nunique() >= 5:
                record(sub, a, b, e, f"{a} vs {b} [validation dates without development games]", "sensitivity",
                       "logodds_change", h, meta, dates)


def trading_experiments(p, meta, dates):
    A1, A2 = G["TRADE_A1"], G["TRADE_A2"]
    for target in ["vol5", "ntr5", "rv5", "flow5", "vol15", "ntr15", "rv15"]:
        allf = list(dict.fromkeys(A2 + G["ALL"]))
        rows = fw.model_rows(p, allf, [target])
        models = {"T0": None, "A1": A1, "A2": A2, "A2+ACT": A2 + G["ACT"], "A2+ACT+CONTENT": A2 + G["ACT"] + G["CONTENT"],
                  "A2+ALL": A2 + G["ALL"], "A2+TIMING": A2 + G["ACT"] + G["TIMING"]}
        dev = rows[rows.split == "development"]
        pr = fit(rows, models, target)
        pr["T0"] = float(dev[target].mean())       # training mean, not zero, for level targets
        if target.startswith("vol"):
            pr["PERSIST"] = rows[rows.split == "validation"]["lv5" if target == "vol5" else "lv15"].to_numpy()
        prim = "primary" if target in ("vol5", "ntr5", "rv5", "flow5") else "secondary"
        Rt = lambda a, b, c, ht: record(pr, a, b, "E7_trading", c, ht, target, int(target[-2:] if target[-2:].isdigit() else target[-1]),
                                        meta, dates, prob=False)
        Rt("A1", "T0", "A1 market history vs training mean", "reference")
        Rt("A2", "A1", "A2 (+ game state) vs A1", "reference")
        Rt("A2+ACT+CONTENT", "A2", "A2+ACT+CONTENT vs A2", prim)
        Rt("A2+ACT", "A2", "A2+ACT vs A2", "secondary")
        Rt("A2+ACT+CONTENT", "A2+ACT", "A2+ACT+CONTENT vs A2+ACT", "secondary")
        Rt("A2+TIMING", "A2+ACT", "A2+ACT+TIMING vs A2+ACT", "secondary")
        Rt("A2+ALL", "A2", "A2+ALL vs A2", "secondary")
        if "PERSIST" in pr:
            Rt("A2", "PERSIST", "A2 vs persistence (past volume)", "reference")


def placebo(p):
    out = []
    allf = list(dict.fromkeys(M2 + G["ALL"]))
    for h in (1, 5):
        rows = fw.model_rows(p, allf, [f"y{h}"]).sort_values(["slug", "minute"]).reset_index(drop=True)
        dev, val = rows[rows.split == "development"].reset_index(drop=True), rows[rows.split == "validation"].reset_index(drop=True)
        for name, extra in [("TIMING", G["TIMING"]), ("CONTENT", G["CONTENT"]), ("ACT", G["ACT"])]:
            base = M3 if name != "ACT" else M2
            r = fw.placebo_test(dev, val, base, extra, f"y{h}", n=200)
            out.append({"experiment": "E5_timing" if name == "TIMING" else "placebo", "group": name, "horizon": h,
                        "base": "M3" if name != "ACT" else "M2", **r})
    for target in ("vol5", "rv5"):
        A2 = G["TRADE_A2"]
        rows = fw.model_rows(p, list(dict.fromkeys(A2 + G["ALL"])), [target]).sort_values(["slug", "minute"]).reset_index(drop=True)
        dev, val = rows[rows.split == "development"].reset_index(drop=True), rows[rows.split == "validation"].reset_index(drop=True)
        r = fw.placebo_test(dev, val, A2, G["ACT"] + G["CONTENT"], target, n=200)
        out.append({"experiment": "E7_trading", "group": "ACT+CONTENT", "horizon": target, "base": "A2", **r})
    pd.DataFrame(out).to_csv(OUT / "placebo_tests.csv", index=False)
    return pd.DataFrame(out)


def adjust(res):
    res["p_holm_primary"] = np.nan
    res["p_bh_secondary"] = np.nan
    for e, g in res[res.hypothesis == "primary"].groupby("experiment"):
        res.loc[g.index, "p_holm_primary"] = fw.holm(g.p_signflip_rmse)
    for e, g in res[res.hypothesis == "secondary"].groupby("experiment"):
        res.loc[g.index, "p_bh_secondary"] = fw.benjamini_hochberg(g.p_signflip_rmse)
    sig = lambda r: (r.rmse_ci_high < 0) or (r.rmse_ci_low > 0)
    res["ci_excludes_zero"] = res.apply(sig, axis=1)
    res["direction"] = np.where(res.rmse_change_pct < 0, "improves", "worsens")
    res["practically_meaningful(>=0.5% RMSE)"] = res.rmse_change_pct.abs() >= .5
    res["status"] = "exploratory (development->validation; validation previously used once for M0-M3 benchmarks)"
    return res


def main():
    p = load()
    meta = meta_games(p)
    dates = meta.game_date_local
    price_experiments(p, meta, dates)
    trading_experiments(p, meta, dates)
    res = adjust(pd.DataFrame(ROWS))
    res.to_csv(OUT / "master_results.csv", index=False)
    pl = placebo(p)
    cols = ["experiment", "comparison", "hypothesis", "target", "horizon", "n_games", "rmse_change_pct", "rmse_ci_low",
            "rmse_ci_high", "p_holm_primary", "mae_change_pct", "prob_rmse_change_pct", "games_improved"]
    print(res[res.hypothesis.isin(["primary", "reference"])][cols].round(3).to_string(index=False))
    print(pl.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
