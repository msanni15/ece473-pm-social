"""Final holdout evaluation (config/final_holdout_spec_APPROVED.json, sha 032e8d82...).

    --mode rehearsal : train = development, test = validation (must reproduce Phase 2 numbers; no test data)
    --mode final     : train = development + validation (149 games), test = the 202 test games, ONCE

Outputs (final mode): research_extension/results/final/
    master_final_results.csv, sensitivity_results.csv, placebo_tests.csv, event_studies.csv, event_paths.csv
"""
import argparse
import hashlib
import json

import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import rx_common as rx
import rx_framework as fw
import phase2_events as pe
from verify_inference import robust_se

SPEC = rx.EXT / "config/final_holdout_spec_APPROVED.json"
SPEC_SHA = "032e8d82d3d5a731bfc0676d5e4d7bf0298f38a661b9a05ec46f3d87fefd7011"
G = json.loads((rx.EXT / "data/processed/social/feature_groups.json").read_text())
M2 = fw.MARKET + fw.GAME
M3 = M2 + G["ACT"]
CONTENT_GROUPS = ["SENT", "PRED", "AVAIL", "TACT", "BREAK", "OPIN", "REACT"]
ABL = ["ACT"] + CONTENT_GROUPS + ["NOVEL", "REPEAT", "PUBLIC", "CRED", "FAN", "AUTO", "RECENCY", "NONSCORE", "DECAY"]
ROWS, SENS = [], []


def splits(mode):
    return (["development"], "validation") if mode == "rehearsal" else (["development", "validation"], "test")


def load(mode, panel_path):
    p = pd.read_parquet(panel_path)
    if mode == "devinternal":     # descriptive consistency check inside development: pilot+Oct -> Nov development games
        p = p[p.split == "development"].copy()
        p["role"] = np.where(p.cohort.isin(["pilot", "oct24"]), "train", np.where(p.cohort == "nov34", "test", "other"))
        return p[p.role != "other"].copy()
    tr, te = splits(mode)
    if mode == "rehearsal":
        p = p[p.split.isin(["development", "validation"])]
        assert not (p.split == "test").any()
    p["role"] = np.where(p.split.isin(tr), "train", np.where(p.split == te, "test", "other"))
    return p[p.role != "other"].copy()


def price_models():
    m = {"M0": None, "M2": M2, "M3": M3, "M3+CONTENT": M3 + G["CONTENT"], "M2+CONTENT": M2 + G["CONTENT"],
         "M3+NOVEL": M3 + G["NOVEL"], "M3+REPEAT": M3 + G["REPEAT"], "M3+PUBLIC": M3 + G["PUBLIC"],
         "M3+NOVEL+REPEAT+PUBLIC": M3 + G["NOVEL"] + G["REPEAT"] + G["PUBLIC"],
         "M3+CONTENT+CRED": M3 + G["CONTENT"] + G["CRED"], "M3+TIMING": M3 + G["TIMING"], "M2+ALL": M2 + G["ALL"]}
    for g in CONTENT_GROUPS + ["CRED", "FAN", "AUTO", "RECENCY", "NONSCORE", "DECAY"]:
        m[f"M3+{g}"] = M3 + G[g]
    for g in ABL:
        m[f"M2+{g}"] = M2 + G[g]
        m[f"ALL-{g}"] = M2 + [c for c in G["ALL"] if c not in G[g]]
    return m


def fit(rows, models, target, estimator="ridge"):
    tr, te = rows[rows.role == "train"], rows[rows.role == "test"]
    pr = fw.predict_models(tr, te, models, target, estimator)
    pr["logit_p"] = te.logit_p.to_numpy()
    pr["pts_now"] = (te.pts_home + te.pts_away + te.groupby("slug").pts_home.shift(1).fillna(0)
                     + te.groupby("slug").pts_away.shift(1).fillna(0)).to_numpy()
    pr["game_date"] = te.game_date.to_numpy()
    return pr, tr


def prob(pr, cols):
    q = pr.copy()
    for c in cols:
        q[c] = expit(q.logit_p + q[c])
    q["y"] = expit(q.logit_p + q.y)
    return q


def record(pr, a, b, exp, comp, htype, target, h, meta, dates, family=None, isprob=True, store=ROWS, subset="all"):
    r = fw.compare(pr, a, b, dates)
    out = {"experiment": exp, "comparison": comp, "hypothesis": htype, "holm_family": family, "subset": subset,
           "target": target, "horizon": h, **{k: r[k] for k in (
               "n_rows", "n_games", "rmse_ref", "rmse_model", "rmse_change_pct", "rmse_ci_low", "rmse_ci_high",
               "rmse_boot_se", "p_signflip_rmse", "mae_ref", "mae_model", "mae_change_pct", "mae_ci_low", "mae_ci_high",
               "games_improved", "date_ci_low", "date_ci_high", "n_dates")}}
    if isprob:
        rq = fw.compare(prob(pr, [a, b]), a, b)
        out.update(prob_rmse_ref=rq["rmse_ref"], prob_rmse_model=rq["rmse_model"], prob_rmse_change_pct=rq["rmse_change_pct"],
                   prob_rmse_ci_low=rq["rmse_ci_low"], prob_rmse_ci_high=rq["rmse_ci_high"],
                   prob_mae_change_pct=rq["mae_change_pct"])
    if htype in ("primary", "reference") and subset == "all":
        gl = pd.DataFrame({"a": (pr[a] - pr.y) ** 2, "b": (pr[b] - pr.y) ** 2, "slug": pr.slug}).groupby("slug").sum()
        se = robust_se(gl, meta)
        out["se_ratio_same_date"] = se["same_date_dependent"] / se["game_independent"]
        out["se_ratio_shared_team"] = se["shared_team_dependent"] / se["game_independent"]
        out["se_ratio_date_or_team"] = se["same_date_or_shared_team"] / se["game_independent"]
    store.append(out)


def subsets(meta_test):
    core = set(pd.read_csv(rx.EXT / "data/processed/fresh_holdout/selected_games.csv").slug)
    flag = pd.read_csv(rx.EXT / "results/phase1/dataset/espn_consistency_audit.csv").set_index("slug").espn_flag
    return {"core110_eligible": set(meta_test.index) & core,
            "exclude_espn_flagged": {s for s in meta_test.index if not bool(flag.get(s, False))}}


PRIMARY_PRICE = [("H1_content", "M3+CONTENT", "M3"), ("H3_novelty", "M3+NOVEL", "M3"),
                 ("H4_credibility", "M3+CONTENT+CRED", "M3+CONTENT"), ("H5_timing", "M3+TIMING", "M3"),
                 ("H8_combined", "M2+ALL", "M2")]


def price(p, meta, dates, mode):
    allf = list(dict.fromkeys(M2 + G["ALL"]))
    sub = subsets(meta[meta.index.isin(p[p.role == "test"].slug)]) if mode == "final" else {}
    for h in fw.HORIZONS:
        t = f"y{h}"
        rows = fw.model_rows(p, allf, [t])
        pr, tr = fit(rows, price_models(), t)
        pr.to_parquet(OUT / f"price_predictions_h{h}.parquet", index=False)
        R = lambda a, b, e, c, ht, fam=None: record(pr, a, b, e, c, ht, "logodds_change", h, meta, dates, fam)
        R("M2", "M0", "reference", "R1: M2 vs no change", "reference", "R1")
        R("M3", "M2", "reference", "R2: M3 (original activity) vs M2", "reference", "F_R2")
        for hyp, a, b in PRIMARY_PRICE:
            R(a, b, hyp, f"{a} vs {b}", "primary", "F_" + hyp.split("_")[0])
        R("M2+CONTENT", "M2", "H1_content", "M2+CONTENT vs M2", "secondary")
        for g in CONTENT_GROUPS:
            R(f"M3+{g}", "M3", "H1_content", f"M3+{g} vs M3", "secondary")
        for g in ["REPEAT", "PUBLIC"]:
            R(f"M3+{g}", "M3", "H3_novelty", f"M3+{g} vs M3", "secondary")
        R("M3+NOVEL", "M3+REPEAT", "H3_novelty", "M3+NOVEL vs M3+REPEAT", "secondary")
        R("M3+NOVEL+REPEAT+PUBLIC", "M3", "H3_novelty", "M3+NOVEL+REPEAT+PUBLIC vs M3", "secondary")
        for g in ["CRED", "FAN", "AUTO"]:
            R(f"M3+{g}", "M3", "H4_credibility", f"M3+{g} vs M3", "secondary")
        R("M3+CRED", "M3+FAN", "H4_credibility", "M3+CRED vs M3+FAN", "secondary")
        for g in ["RECENCY", "NONSCORE", "DECAY"]:
            R(f"M3+{g}", "M3", "H5_timing", f"M3+{g} vs M3", "secondary")
        for name, mask in [("scoring minutes", pr.pts_now > 0), ("non-scoring minutes", pr.pts_now == 0)]:
            for a, b in [("M3", "M2"), ("M3+TIMING", "M3"), ("M3+CONTENT", "M3")]:
                record(pr[mask], a, b, "H5_timing", f"{a} vs {b} [{name}]", "secondary", "logodds_change", h, meta, dates)
        for g in ABL:
            R(f"M2+{g}", "M2", "H8_combined", f"add-one: M2+{g} vs M2", "secondary")
            R("M2+ALL", f"ALL-{g}", "H8_combined", f"drop-one: ALL vs ALL-{g}", "secondary")
        # sensitivities on the same predictions (game subsets) and OLS refits for primaries
        for sname, slugs in sub.items():
            s = pr[pr.slug.isin(slugs)]
            for hyp, a, b in PRIMARY_PRICE + [("R2", "M3", "M2"), ("R1", "M2", "M0")]:
                record(s, a, b, hyp, f"{a} vs {b}", "sensitivity", "logodds_change", h, meta, dates, store=SENS, subset=sname)
        prim_models = {k: v for k, v in price_models().items() if k in {"M0", "M2", "M3", "M3+CONTENT", "M3+NOVEL",
                                                                         "M3+CONTENT+CRED", "M3+TIMING", "M2+ALL"}}
        po, _ = fit(rows, prim_models, t, estimator="ols")
        for hyp, a, b in PRIMARY_PRICE + [("R2", "M3", "M2")]:
            record(po, a, b, hyp, f"{a} vs {b}", "sensitivity", "logodds_change", h, meta, dates, store=SENS, subset="OLS")


def trading(p, meta, dates, mode):
    A1, A2 = G["TRADE_A1"], G["TRADE_A2"]
    sub = subsets(meta[meta.index.isin(p[p.role == "test"].slug)]) if mode == "final" else {}
    for target in ["vol5", "ntr5", "rv5", "flow5", "vol15", "ntr15", "rv15"]:
        rows = fw.model_rows(p, list(dict.fromkeys(A2 + G["ALL"])), [target])
        models = {"T0": None, "A1": A1, "A2": A2, "A2+ACT": A2 + G["ACT"], "A2+ACT+CONTENT": A2 + G["ACT"] + G["CONTENT"],
                  "A2+ALL": A2 + G["ALL"], "A2+TIMING": A2 + G["ACT"] + G["TIMING"]}
        pr, tr = fit(rows, models, target)
        pr["T0"] = float(tr[target].mean())
        h = int(target[-2:]) if target[-2:].isdigit() else int(target[-1])
        prim = target in ("vol5", "ntr5", "rv5", "flow5")
        Rt = lambda a, b, c, ht, fam=None, store=ROWS, subset="all", d=pr: record(d, a, b, "H7_trading", c, ht, target, h, meta, dates, fam, False, store, subset)
        Rt("A1", "T0", "R7: A1 vs training mean", "reference")
        Rt("A2", "A1", "R7: A2 vs A1", "reference")
        Rt("A2+ACT+CONTENT", "A2", "A2+ACT+CONTENT vs A2", "primary" if prim else "secondary", "F_H7" if prim else None)
        Rt("A2+ACT", "A2", "A2+ACT vs A2", "secondary")
        Rt("A2+ACT+CONTENT", "A2+ACT", "A2+ACT+CONTENT vs A2+ACT", "secondary")
        Rt("A2+TIMING", "A2+ACT", "A2+ACT+TIMING vs A2+ACT", "secondary")
        Rt("A2+ALL", "A2", "A2+ALL vs A2", "secondary")
        if prim:
            for sname, slugs in sub.items():
                Rt("A2+ACT+CONTENT", "A2", "A2+ACT+CONTENT vs A2", "sensitivity", store=SENS, subset=sname, d=pr[pr.slug.isin(slugs)])


def adjust(res):
    res["p_holm"] = np.nan
    for fam, g in res[res.holm_family.notna() & res.hypothesis.isin(["primary", "reference"])].groupby("holm_family"):
        res.loc[g.index, "p_holm"] = fw.holm(g.p_signflip_rmse)
    res["p_bh_secondary"] = np.nan
    for e, g in res[res.hypothesis == "secondary"].groupby("experiment"):
        res.loc[g.index, "p_bh_secondary"] = fw.benjamini_hochberg(g.p_signflip_rmse)
    padj = res.p_holm.fillna(res.p_bh_secondary)

    def verdict(r, pa):
        if r.rmse_ci_high < 0 and pa < .05:
            return "supported (improves)"
        if r.rmse_ci_low > 0 and pa < .05:
            return "significantly worse"
        if r.rmse_ci_low >= -.5 and r.rmse_ci_high <= .5:
            return "no detectable effect; negligible (CI within +/-0.5%)"
        return "inconclusive (CI includes 0 and exceeds +/-0.5%)"
    res["verdict"] = [verdict(r, pa if pd.notna(pa) else r.p_signflip_rmse) for r, pa in zip(res.itertuples(), padj)]
    return res


def placebo(p):
    out = []
    allf = list(dict.fromkeys(M2 + G["ALL"]))
    for h in (1, 5):
        rows = fw.model_rows(p, allf, [f"y{h}"]).sort_values(["slug", "minute"]).reset_index(drop=True)
        tr, te = rows[rows.role == "train"].reset_index(drop=True), rows[rows.role == "test"].reset_index(drop=True)
        for name, base in [("TIMING", M3), ("CONTENT", M3), ("ACT", M2)]:
            r = fw.placebo_test(tr, te, base, G[name], f"y{h}", n=200)
            out.append({"group": name, "target": f"y{h}", "base": "M3" if name != "ACT" else "M2", **r})
    for target in ("vol5", "rv5"):
        A2 = G["TRADE_A2"]
        rows = fw.model_rows(p, list(dict.fromkeys(A2 + G["ALL"])), [target]).sort_values(["slug", "minute"]).reset_index(drop=True)
        tr, te = rows[rows.role == "train"].reset_index(drop=True), rows[rows.role == "test"].reset_index(drop=True)
        r = fw.placebo_test(tr, te, A2, G["ACT"] + G["CONTENT"], target, n=200)
        out.append({"group": "ACT+CONTENT", "target": target, "base": "A2", **r})
    return pd.DataFrame(out)


def events(p_all):
    """phase2_events definitions on test games; thresholds from development rows (as frozen)."""
    dev = p_all[p_all.split == "development"]
    test = p_all[p_all.role == "test"].sort_values(["slug", "minute"]).reset_index(drop=True)
    posts = pd.read_parquet(rx.EXT / "data/processed/social/posts_features.parquet")
    posts = posts[posts.slug.isin(set(test.slug))]
    posts = posts[(posts.observable_at >= posts.tip_utc) & (posts.observable_at <= posts.final_play_utc)].drop_duplicates(["slug", "uri"])
    sign = np.select([posts.sentiment_target.eq("home"), posts.sentiment_target.eq("away")], [1, -1], 0)
    posts = posts.assign(direction=posts.avail_direction * sign, minute=posts.observable_at.dt.floor("min"))

    def ev_from(df):
        e = df[df.direction != 0].groupby(["slug", "minute"]).direction.sum().reset_index()
        e["direction"] = np.sign(e.direction)
        return e[e.direction != 0]

    results, paths = [], []
    studies = [("b_potentially_novel_availability", posts[posts.novelty_class.eq("potentially_novel") & posts.availability]),
               ("c_credible_availability", posts[posts.availability & posts.credible_source.fillna(False).astype(bool)]),
               ("c_fan_availability", posts[posts.availability & posts.source_category.eq("general_fan")]),
               ("b_repeated_availability", posts[posts.novelty_class.eq("repeated_information") & posts.availability])]
    q = test[test.in_game].copy()
    q["pts3"] = q.groupby("slug").pts_tot.transform(lambda s: s.rolling(3, min_periods=1).sum())
    devq = dev[dev.in_game]
    thr_s = devq.sent_net5.abs().quantile(.95)
    d = q[(q.sent_net5.abs() >= thr_s) & (q.pts3 == 0)]
    studies.append(("d_strong_sentiment_no_recent_scoring", d.assign(direction=np.sign(d.sent_net5))[["slug", "minute", "direction"]]))
    for name, df in studies:
        e = df if name.startswith("d_") else ev_from(df)
        r, pth = pe.summarize(name, test, e, "test games; definitions and thresholds frozen from Phase 2")
        if name == "c_credible_availability":
            pl1 = [np.nanmean(pe.paths(test, x)[:, pe.K == 1]) for x in pe.placebo_events(test, e, 200)]
            r["placebo_post_1min_mean"] = float(np.nanmean(pl1))
            r["placebo_post_1min_q025"], r["placebo_post_1min_q975"] = map(float, np.nanquantile(pl1, [.025, .975]))
            r["p_placebo_ge_actual_1min"] = float(np.mean(np.array(pl1) >= r["post_1min_mean"]))
            r["note"] = "pre-specified single-window replication (1-min) of an exploratory, unverified-event observation"
        results.append(r); paths.append(pth)
    # attention bursts vs matched controls, threshold from development
    thr_b = devq.n_t0.quantile(.95)
    q["event"] = (q.n_t0 >= thr_b) & (q.pts3 == 0) & (q.n_t0 > 0)
    q = q.dropna(subset=["y5", "rv_past5", "lv5"])
    for col, bins in [("stage", [-1, 360, 720, 1440, 2160, 2880, 1e6])]:
        q[col] = pd.cut(q.sec_remaining, bins).astype(str)
    q["margin"] = pd.cut(q.score_diff.abs(), [-1, 3, 8, 15, 100]).astype(str)
    q["prob"] = pd.cut(q.p_home, [0, .2, .4, .6, .8, 1], include_lowest=True).astype(str)
    q["vol_t"] = pd.qcut(q.rv_past5.rank(method="first"), 3, labels=False).astype(str)
    q["liq_t"] = pd.qcut(q.lv5.rank(method="first"), 3, labels=False).astype(str)
    cand = q[q.pts3 == 0].reset_index(drop=True)
    ti, ci = fw.matched_controls(cand, cand.event, {"stage": None, "margin": None, "prob": None, "vol_t": None, "liq_t": None})
    diff = cand.loc[ti, "y5"].abs().to_numpy() - cand.loc[ci, "y5"].abs().to_numpy()
    m, lo, hi, n, g = pe.cluster_mean_ci(diff, cand.loc[ti, "slug"].to_numpy())
    results.append({"study": "a_attention_bursts_no_recent_scoring", "events": int(cand.event.sum()), "matched_events": int(len(ti)),
                    "games": int(cand.loc[ti, "slug"].nunique()), "post_5min_mean": m, "post_5min_ci_low": lo, "post_5min_ci_high": hi,
                    "metric": "difference in |5-min log-odds change| (event - matched control)"})
    return pd.DataFrame(results), pd.concat(paths)


def main():
    global OUT
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["rehearsal", "devinternal", "final"], required=True)
    ap.add_argument("--panel", default=str(rx.EXT / "data/processed/social/minute_panel.parquet"))
    ap.add_argument("--out", default=None)
    ap.add_argument("--skip-extras", action="store_true", help="primary/secondary only (no placebo/events)")
    a = ap.parse_args()
    assert hashlib.sha256(SPEC.read_bytes()).hexdigest() == SPEC_SHA, "approved spec changed"
    OUT = rx.EXT / (a.out or {"final": "results/final", "rehearsal": "results/final_rehearsal",
                              "devinternal": "results/final_devinternal"}[a.mode])
    OUT.mkdir(parents=True, exist_ok=True)
    p = load(a.mode, a.panel)
    meta = p.drop_duplicates("slug").set_index("slug")[["game_date", "home", "away"]].rename(columns={"game_date": "game_date_local"})
    dates = meta.game_date_local
    print("train games", p[p.role == "train"].slug.nunique(), "| test games", p[p.role == "test"].slug.nunique(), flush=True)
    price(p, meta, dates, a.mode)
    trading(p, meta, dates, a.mode)
    res = adjust(pd.DataFrame(ROWS))
    res.to_csv(OUT / "master_final_results.csv", index=False)
    if SENS:
        pd.DataFrame(SENS).to_csv(OUT / "sensitivity_results.csv", index=False)
    print(res[res.hypothesis.isin(["primary", "reference"])][["comparison", "target", "horizon", "n_rows", "n_games",
          "rmse_change_pct", "rmse_ci_low", "rmse_ci_high", "p_holm", "verdict"]].round(4).to_string(index=False), flush=True)
    if not a.skip_extras:
        pl = placebo(p)
        pl.to_csv(OUT / "placebo_tests.csv", index=False)
        ev, paths = events(pd.read_parquet(a.panel).assign(role=lambda d: np.where(d.split.isin(splits(a.mode)[0]), "train",
                                                                     np.where(d.split == splits(a.mode)[1], "test", "other"))))
        ev.to_csv(OUT / "event_studies.csv", index=False)
        paths.to_csv(OUT / "event_paths.csv", index=False)
        print(pl.round(3).to_string(index=False))
        print(ev.round(4).T.to_string())


if __name__ == "__main__":
    main()
