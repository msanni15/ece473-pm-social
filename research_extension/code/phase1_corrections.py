"""Task 1: original versus corrected results on the original 66 games (EXPLORATORY).

Design held fixed: train on pilot + October (32 games), test on November (34 games),
ridge alpha=1, training-only standardization, whole-game bootstrap (10,000, seed 473).
These 34 test games were examined by the original study, so every result here is
exploratory, not confirmatory.

Outputs: research_extension/results/phase1/corrections/
"""
import argparse
import json

import numpy as np
import pandas as pd
from scipy.special import expit

import rx_common as rx
import rx_data as dd
import rx_framework as fw

OUT = rx.EXT / "results/phase1/corrections"
OUT.mkdir(parents=True, exist_ok=True)
SOCIAL_COLS = ["posts_home", "posts_away", "abn_home", "abn_away", "imbalance", "injury_home", "injury_away", "bsky_ok"]
FEATS = fw.MARKET + fw.GAME + fw.BSKY_ORIG
GAMES = dd.original_games().set_index("slug")
DATES = GAMES.game_date_local
PAIRS = [("M1", "M0"), ("M2", "M0"), ("M2", "M1"), ("M3", "M2")]


def split(panel):
    panel["cohort"] = panel.slug.map(GAMES.cohort)
    return panel


def evaluate(panel, label, horizons=fw.HORIZONS, targets_rule="per_horizon", estimator="ridge", subsets=None):
    rows, preds = [], {}
    for h in horizons:
        tg = ["y1", "y5"] if targets_rule == "original" else [f"y{h}"]
        r = fw.model_rows(panel, FEATS, tg)
        tr, te = r[r.cohort.isin(["pilot", "oct24"])], r[r.cohort == "nov34"]
        pr = fw.predict_models(tr, te, fw.MODELS, f"y{h}", estimator)
        pr = pr.merge(te[["slug", "minute", "p_home", "logit_p", "sec_remaining"]], on=["slug", "minute"])
        preds[h] = pr
        for a, b in PAIRS:
            rows.append(fw.compare(pr, a, b, DATES, {**label, "horizon": h, "estimator": estimator,
                                                    "n_train_rows": len(tr), "n_train_games": tr.slug.nunique()}))
    return rows, preds


def variant_panels(include_std: bool):
    m_orig = dd.market_original()
    soc_orig = m_orig[["slug", "minute"] + SOCIAL_COLS]
    m_base_orig = m_orig.drop(columns=SOCIAL_COLS)
    m_trade = dd.market_trades_only()
    m_base_trade = m_trade.drop(columns=SOCIAL_COLS)
    posts = dd.original_posts()
    cov = dd.original_coverage(m_orig)
    soc_obs = dd.social_minutes(posts, m_orig, "observable_at", cov)
    soc_sort_check = dd.social_minutes(posts, m_orig, "sort_at", cov)
    v = {}
    v["V0_original_reproduced"] = (m_base_orig, soc_orig)
    v["V1_trades_only_price"] = (m_base_trade, soc_orig)
    v["V2_observable_at_timestamps"] = (m_base_orig, soc_obs)
    j = soc_orig.merge(soc_sort_check, on=["slug", "minute"], suffixes=("_o", "_r"), validate="one_to_one")
    checks = {"sort_at_rebuild_matches_original_counts": bool(all(
        np.array_equal(j[f"{c}_o"].fillna(-1).to_numpy(), j[f"{c}_r"].fillna(-1).to_numpy())
        for c in ("posts_home", "posts_away", "injury_home", "injury_away")))}
    if include_std:
        slugs = tuple(sorted(GAMES.index))
        sp, sw = dd.std_posts_for(slugs)
        scov = dd.std_coverage(sw, m_orig[["slug", "minute"]])
        sp_ret = sp[sp.retained]
        v["V3_standardized_queries"] = (m_base_orig, dd.social_minutes(sp_ret, m_orig, "sort_at", scov))
        v["V3b_standardized_queries_no_relevance_rule"] = (m_base_orig, dd.social_minutes(sp, m_orig, "sort_at", scov))
        v["V4_all_corrections"] = (m_base_trade, dd.social_minutes(sp_ret, m_orig, "observable_at", scov))
        checks["std_posts_total"] = int(len(sp))
        checks["std_posts_retained"] = int(sp.retained.sum())
        checks["std_windows_not_ok"] = int((sw.status != "ok").sum())
    else:
        v["V4_all_corrections_except_queries"] = (m_base_trade, soc_obs)
    return v, checks


def timing_diagnostics():
    p = dd.original_posts()
    p = p[p.sort_at >= p.tip_utc]
    moved = p.observable_at.dt.floor("min") != p.sort_at.dt.floor("min")
    lag = (p.indexed_at - p.created_at).dt.total_seconds()
    return {"in_game_posts": int(len(p)), "posts_moved_to_later_minute": int(moved.sum()),
            "share_moved": float(moved.mean()),
            "indexed_minus_created_seconds_quantiles": {q: float(lag.quantile(q)) for q in (.01, .5, .9, .99)},
            "created_after_indexed": int((lag < 0).sum())}


def extremes_and_stages(preds, label):
    """Sensitivity of M2-vs-M0 and M3-vs-M2 to extreme observations, stages and price ranges."""
    rows = []
    for h, pr in preds.items():
        pr = pr.copy()
        stage = np.select([pr.sec_remaining > 2160, pr.sec_remaining > 1440, pr.sec_remaining > 720,
                           pr.sec_remaining > 360, pr.sec_remaining > 0],
                          ["Q1", "Q2", "Q3", "Q4 first half", "Q4 last 6 min"], "OT/end")
        prob = pd.cut(pr.p_home, [0, .1, .3, .7, .9, 1.0], include_lowest=True).astype(str)
        subsets = {"all": np.ones(len(pr), bool),
                   "exclude_p_outside_5_95": pr.p_home.between(.05, .95).to_numpy(),
                   "exclude_logit_clip": pr.p_home.between(.01, .99, inclusive="neither").to_numpy()}
        for s in np.unique(stage):
            subsets[f"stage={s}"] = stage == s
        for b in prob.unique():
            subsets[f"prob={b}"] = (prob == b).to_numpy()
        for name, mask in subsets.items():
            sub = pr[mask]
            if sub.slug.nunique() < 5:
                continue
            for a, b in [("M2", "M0"), ("M3", "M2")]:
                rows.append(fw.compare(sub, a, b, DATES, {**label, "horizon": h, "subset": name}))
        # probability-scale errors (forecast probability vs realised probability, clipped logits)
        pp = pr.copy()
        for mdl in ("M0", "M2", "M3"):
            pp[mdl] = expit(pp.logit_p + pp[mdl])
        pp["y"] = expit(pp.logit_p + pp.y)
        for a, b in [("M2", "M0"), ("M3", "M2")]:
            rows.append(fw.compare(pp, a, b, DATES, {**label, "horizon": h, "subset": "probability_scale"}))
    return rows


def winsorized(panel, label):
    """Predefined alternative target: winsorize at training 0.5%/99.5% quantiles (fit and score)."""
    rows = []
    for h in fw.HORIZONS:
        r = fw.model_rows(panel, FEATS, [f"y{h}"]).copy()
        tr = r[r.cohort.isin(["pilot", "oct24"])]
        lo, hi = tr[f"y{h}"].quantile([.005, .995])
        r[f"y{h}w"] = r[f"y{h}"].clip(lo, hi)
        tr, te = r[r.cohort.isin(["pilot", "oct24"])], r[r.cohort == "nov34"]
        pr = fw.predict_models(tr, te, fw.MODELS, f"y{h}w")
        for a, b in [("M2", "M0"), ("M3", "M2")]:
            rows.append(fw.compare(pr, a, b, DATES, {**label, "horizon": h, "subset": f"winsorized_target_[{lo:.2f},{hi:.2f}]"}))
    return rows


def liquidity(preds, panel, label):
    ing = panel[panel.in_game]
    liq = ing.groupby("slug").volume_usd.sum() / ing.groupby("slug").size()
    rows = []
    test_liq = liq[liq.index.isin(GAMES.index[GAMES.cohort == "nov34"])]
    terc = pd.qcut(test_liq, 3, labels=["low", "middle", "high"])
    for h, pr in preds.items():
        for t in ["low", "middle", "high"]:
            sub = pr[pr.slug.isin(terc.index[terc == t])]
            for a, b in [("M2", "M0"), ("M3", "M2")]:
                rows.append(fw.compare(sub, a, b, DATES, {**label, "horizon": h, "subset": f"test_liquidity_{t}"}))
    summary = liq.groupby(liq.index.map(GAMES.cohort)).describe()[["count", "min", "50%", "max"]]
    return rows, summary


def training_composition(panel, label):
    """Does training on the liquid pilot games matter? Train on October only vs pilot+October."""
    rows = []
    for h in (1,):
        r = fw.model_rows(panel, FEATS, [f"y{h}"])
        te = r[r.cohort == "nov34"]
        for name, coh in {"train_pilot+oct24": ["pilot", "oct24"], "train_oct24_only": ["oct24"],
                          "train_pilot_only": ["pilot"]}.items():
            tr = r[r.cohort.isin(coh)]
            pr = fw.predict_models(tr, te, fw.MODELS, f"y{h}")
            for a, b in [("M2", "M0"), ("M3", "M2")]:
                rows.append(fw.compare(pr, a, b, DATES, {**label, "horizon": h, "subset": name}))
    return rows


def bounce(m_trade, soc, label):
    """Is the market model's gain partly last-trade bounce? Alternative price constructions."""
    rows, ac = [], []
    for price in ("p_last", "p_med5", "p_vwap"):
        panel = split(fw.build_panel(m_trade, soc, price_col=price))
        ing = panel[panel.in_game].copy()
        ing["lag"] = ing.groupby("slug").dlogit.shift(1)
        x = ing.dropna(subset=["dlogit", "lag"])
        ac.append({"price": price, "lag1_autocorr": float(np.corrcoef(x.dlogit, x.lag)[0, 1]),
                   "share_zero_change": float((ing.dlogit == 0).mean())})
        r = fw.model_rows(panel, FEATS, ["y1"])
        tr, te = r[r.cohort.isin(["pilot", "oct24"])], r[r.cohort == "nov34"]
        models = {"M0": None, "M1": fw.MARKET, "M2": fw.MARKET + fw.GAME,
                  "M2_no_price_lags": [c for c in fw.MARKET + fw.GAME if not c.startswith("dlogit_lag")],
                  "M2_no_espn_gap": [c for c in fw.MARKET + fw.GAME if c != "espn_gap"],
                  "price_lags_only": [f"dlogit_lag{k}" for k in range(5)],
                  "espn_gap_only": ["espn_gap"]}
        pr = fw.predict_models(tr, te, models, "y1")
        for a in models:
            if a != "M0":
                rows.append(fw.compare(pr, a, "M0", DATES, {**label, "horizon": 1, "price": price}))
    # Mixed: last-trade features, bounce-robust (median-of-last-5) target
    panel_last = split(fw.build_panel(m_trade, soc, price_col="p_last"))
    panel_med = split(fw.build_panel(m_trade, soc, price_col="p_med5"))
    panel_last["y1_med5"] = panel_med["y1"].to_numpy()
    r = fw.model_rows(panel_last, FEATS, ["y1", "y1_med5"])
    tr, te = r[r.cohort.isin(["pilot", "oct24"])], r[r.cohort == "nov34"]
    pr = fw.predict_models(tr, te, {"M0": None, "M1": fw.MARKET, "M2": fw.MARKET + fw.GAME}, "y1_med5")
    for a in ("M1", "M2"):
        rows.append(fw.compare(pr, a, "M0", DATES, {**label, "horizon": 1, "price": "features=p_last,target=p_med5"}))
    return rows, pd.DataFrame(ac)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--std", action="store_true", help="include standardized-query variants")
    args = ap.parse_args()
    variants, checks = variant_panels(args.std)
    allrows, preds_by = [], {}
    # exact original specification (sample requires y1 and y5), for the reproduction row
    m0, s0 = variants["V0_original_reproduced"]
    p0 = split(fw.build_panel(m0, s0))
    rws, _ = evaluate(p0, {"variant": "V0_original_exact_sample_rule"}, horizons=(1, 5), targets_rule="original")
    allrows += rws
    for name, (m, s) in variants.items():
        panel = split(fw.build_panel(m, s))
        rws, preds = evaluate(panel, {"variant": name})
        allrows += rws
        preds_by[name] = (panel, preds)
    res = pd.DataFrame(allrows)
    res.to_csv(OUT / "variant_comparisons.csv", index=False)

    final = "V4_all_corrections" if args.std else "V4_all_corrections_except_queries"
    panel, preds = preds_by[final]
    sens = extremes_and_stages(preds, {"variant": final}) + winsorized(panel, {"variant": final})
    lrows, lsum = liquidity(preds, panel, {"variant": final})
    sens += lrows + training_composition(panel, {"variant": final})
    pd.DataFrame(sens).to_csv(OUT / "sensitivity_extremes_stages_liquidity.csv", index=False)
    lsum.to_csv(OUT / "liquidity_by_cohort_usd_per_ingame_minute.csv")
    m_trade = dd.market_trades_only().drop(columns=SOCIAL_COLS)
    brows, ac = bounce(m_trade, variants[final][1], {"variant": final})
    pd.DataFrame(brows).to_csv(OUT / "price_measurement_bounce.csv", index=False)
    ac.to_csv(OUT / "price_measurement_autocorr.csv", index=False)
    checks["timing"] = timing_diagnostics()
    (OUT / "checks.json").write_text(json.dumps(checks, indent=2, default=str))
    show = res[(res.horizon == 1) & res.model.isin(["M2", "M3"]) & ((res.model + res.vs).isin(["M2M0", "M3M2"]))]
    print(show[["variant", "model", "vs", "n_rows", "rmse_change_pct", "rmse_ci_low", "rmse_ci_high",
                "mae_change_pct", "mae_ci_low", "mae_ci_high", "games_improved"]].round(3).to_string(index=False))
    print(json.dumps(checks, indent=1, default=str))


if __name__ == "__main__":
    main()
