"""Historical replication evaluation (config/historical_replication_spec.json, frozen before any historical result).

Expanding-window forward chaining by calendar month: every eligible game in month m is predicted by models fitted on
all eligible games from earlier months (a month is tested only if >= 30 eligible games precede it). The frozen model
definitions, comparison, Holm / BH and decision rules of code/phase3_holdout.py are reused unchanged.

Pools:  historical_pool = tested games of P1-P5 (never used in any earlier model; PRIMARY)
        P6_previously_evaluated = the 351 games of 2026-27 (reported separately; NOT unseen)
Modes:  rehearsal  : code check on already-evaluated data - single split dev+val -> test on the 351-game panel; must
                     reproduce results/final/master_final_results.csv primary rows exactly (no historical data touched)
        main       : primary, reference, secondary, conditional, OLS, dependence and event-study results
        placebo    : forward-chained time-shift placebos (200 draws), rv5 first
Outputs: results/historical/*.csv
"""
import argparse
import hashlib
import json

import numpy as np
import pandas as pd

import rx_common as rx
import rx_framework as fw
import phase2_events as pe
import phase3_holdout as ph
from verify_inference import robust_se

SPEC = rx.EXT / "config/historical_replication_spec.json"
SPEC_SHA = "c613dbc4766fe18738f74f5d92abbc9a9c1bb2ac0521efb6d583da49c50c24de"
H = rx.EXT / "data/historical/processed"
OUT = rx.EXT / "results/historical"
G, M2, M3 = ph.G, ph.M2, ph.M3
P6 = "2026-27 regular (previously evaluated)"
MIN_PRIOR_GAMES = 30
PRIMARY_DRAWS, SECONDARY_DRAWS = fw.bootstrap_change.__defaults__, ("rmse", 2000, fw.SEED)


def set_draws(defaults):
    fw.bootstrap_change.__defaults__ = defaults
    fw.signflip_p.__defaults__ = defaults


# ----------------------------------------------------------------------------- data
def load():
    hist = pd.read_parquet(H / "minute_panel_hist.parquet")
    orig = pd.read_parquet(rx.EXT / "data/processed/social/minute_panel.parquet")
    posts = pd.read_parquet(rx.EXT / "data/processed/social/posts_features.parquet")
    ing = posts[(posts.observable_at >= posts.tip_utc) & (posts.observable_at <= posts.final_play_utc)].drop_duplicates(["slug", "uri"])
    orig = orig.assign(period=P6, game_type="regular", eligible_trading=True,
                       ingame_relevant_posts_game=orig.slug.map(ing.groupby("slug").size()).fillna(0).astype(int))
    p = pd.concat([hist, orig], ignore_index=True)
    p["month"] = p.game_date.str[:7]
    p["postseason"] = p.game_type.isin(["playoffs", "play-in"])
    n = p.ingame_relevant_posts_game
    p["attention_group"] = np.select([n == 0, n < 10, n < 50], ["zero", "low (1-9)", "medium (10-49)"], "high (>=50)")
    meta = p.drop_duplicates("slug").set_index("slug")[["game_date", "home", "away"]].rename(columns={"game_date": "game_date_local"})
    return p, meta


CARRY = ["period", "month", "game_type", "postseason", "attention_group", "ingame_relevant_posts_game"]


def fit_fc(rows, models, target, estimator="ridge"):
    """Forward-chained predictions; returns predictions for every tested month and the per-row training mean."""
    months = sorted(rows.month.unique())
    out = []
    for m in months:
        prior = rows[rows.month < m]
        if prior.slug.nunique() < MIN_PRIOR_GAMES:
            continue
        test = rows[rows.month == m]
        r2 = pd.concat([prior.assign(role="train"), test.assign(role="test")], ignore_index=True)
        pr, tr = ph.fit(r2, models, target, estimator)
        te = r2[r2.role == "test"]
        for c in CARRY:
            pr[c] = te[c].to_numpy()
        pr["T0"] = float(tr[target].mean())
        pr["train_games"] = tr.slug.nunique()
        out.append(pr)
    return pd.concat(out, ignore_index=True)


# ----------------------------------------------------------------------------- comparisons
def pools(pr):
    hp = pr[pr.period != P6]
    sub = {"historical_pool": hp, "P6_previously_evaluated": pr[pr.period == P6]}
    cond = {"social_active (>=1 post)": hp[hp.ingame_relevant_posts_game >= 1]}
    for k in (5, 10, 25, 50):
        cond[f">= {k} posts"] = hp[hp.ingame_relevant_posts_game >= k]
    for g in ["zero", "low (1-9)", "medium (10-49)", "high (>=50)"]:
        cond[f"attention: {g}"] = hp[hp.attention_group == g]
    cond["regular season"], cond["postseason (play-in + playoffs)"] = hp[~hp.postseason], hp[hp.postseason]
    for per in sorted(hp.period.unique()):
        cond[f"period: {per}"] = hp[hp.period == per]
    return sub, cond


ROWS = []


def rec(pr, a, b, exp, comp, htype, target, h, meta, dates, family=None, isprob=True, subset="historical_pool"):
    if pr.slug.nunique() < 5:
        return
    store = []
    ph.record(pr, a, b, exp, comp, htype, target, h, meta, dates, family, isprob, store=store, subset="all" if htype in ("primary", "reference") else subset)
    store[0]["subset"] = subset
    store[0]["n_test_months"] = pr.month.nunique()
    ROWS.append(store[0])


def price(p, meta, dates, quick=False):
    allf = list(dict.fromkeys(M2 + G["ALL"]))
    for h in fw.HORIZONS:
        t = f"y{h}"
        rows = fw.model_rows(p, allf, [t])
        pr = fit_fc(rows, ph.price_models(), t)
        pr.to_parquet(H / f"hist_price_predictions_h{h}.parquet", index=False)
        sub, cond = pools(pr)
        hp = sub["historical_pool"]
        set_draws(PRIMARY_DRAWS)
        R = lambda a, b, e, c, ht, fam=None: rec(hp, a, b, e, c, ht, "logodds_change", h, meta, dates, fam)
        R("M2", "M0", "reference", "R1: M2 vs no change", "reference", "R1")
        R("M3", "M2", "reference", "R2: M3 (original activity) vs M2", "reference", "F_R2")
        for hyp, a, b in ph.PRIMARY_PRICE:
            R(a, b, hyp, f"{a} vs {b}", "primary", "F_" + hyp.split("_")[0])
        set_draws(SECONDARY_DRAWS)
        if not quick:
            R("M2+CONTENT", "M2", "H1_content", "M2+CONTENT vs M2", "secondary")
            for g in ph.CONTENT_GROUPS:
                R(f"M3+{g}", "M3", "H1_content", f"M3+{g} vs M3", "secondary")
            for g in ["REPEAT", "PUBLIC"]:
                R(f"M3+{g}", "M3", "H3_novelty", f"M3+{g} vs M3", "secondary")
            for g in ["CRED", "FAN", "AUTO"]:
                R(f"M3+{g}", "M3", "H4_credibility", f"M3+{g} vs M3", "secondary")
            for g in ["RECENCY", "NONSCORE", "DECAY"]:
                R(f"M3+{g}", "M3", "H5_timing", f"M3+{g} vs M3", "secondary")
            for g in ph.ABL:
                R(f"M2+{g}", "M2", "H8_combined", f"add-one: M2+{g} vs M2", "secondary")
                R("M2+ALL", f"ALL-{g}", "H8_combined", f"drop-one: ALL vs ALL-{g}", "secondary")
        comps = [("R1", "M2", "M0"), ("R2", "M3", "M2")] + [(hyp, a, b) for hyp, a, b in ph.PRIMARY_PRICE]
        for sname, d in [("P6_previously_evaluated", sub["P6_previously_evaluated"])] + list(cond.items()):
            for hyp, a, b in comps:
                rec(d, a, b, hyp, f"{a} vs {b}", "previously_evaluated" if sname.startswith("P6") else "conditional",
                    "logodds_change", h, meta, dates, subset=sname)
        po = fit_fc(rows, {k: v for k, v in ph.price_models().items() if k in {"M0", "M2", "M3", "M3+CONTENT", "M3+NOVEL",
                                                                              "M3+CONTENT+CRED", "M3+TIMING", "M2+ALL"}}, t, "ols")
        po = po[po.period != P6]
        for hyp, a, b in comps[1:]:
            rec(po, a, b, hyp, f"{a} vs {b}", "sensitivity", "logodds_change", h, meta, dates, subset="OLS")


def trading(p, meta, dates, quick=False):
    A1, A2 = G["TRADE_A1"], G["TRADE_A2"]
    tp = p[p.eligible_trading.fillna(False).astype(bool)]
    for target in ["vol5", "ntr5", "rv5", "flow5"] + ([] if quick else ["vol15", "ntr15", "rv15"]):
        rows = fw.model_rows(tp, list(dict.fromkeys(A2 + G["ALL"])), [target])
        models = {"A1": A1, "A2": A2, "A2+ACT": A2 + G["ACT"], "A2+ACT+CONTENT": A2 + G["ACT"] + G["CONTENT"],
                  "A2+ALL": A2 + G["ALL"], "A2+TIMING": A2 + G["ACT"] + G["TIMING"]}
        pr = fit_fc(rows, models, target)
        pr.to_parquet(H / f"hist_trading_predictions_{target}.parquet", index=False)
        h = int(target[-2:]) if target[-2:].isdigit() else int(target[-1])
        prim = target in ("vol5", "ntr5", "rv5", "flow5")
        sub, cond = pools(pr)
        hp = sub["historical_pool"]
        set_draws(PRIMARY_DRAWS)
        Rt = lambda d, a, b, c, ht, fam=None, subset="historical_pool": rec(d, a, b, "H7_trading", c, ht, target, h, meta, dates, fam, False, subset)
        Rt(hp, "A1", "T0", "R7: A1 vs training mean", "reference")
        Rt(hp, "A2", "A1", "R7: A2 vs A1", "reference")
        Rt(hp, "A2+ACT+CONTENT", "A2", "A2+ACT+CONTENT vs A2", "primary" if prim else "secondary", "F_H7" if prim else None)
        set_draws(SECONDARY_DRAWS)
        for a, b, c in [("A2+ACT", "A2", "A2+ACT vs A2"), ("A2+ACT+CONTENT", "A2+ACT", "A2+ACT+CONTENT vs A2+ACT"),
                        ("A2+TIMING", "A2+ACT", "A2+ACT+TIMING vs A2+ACT"), ("A2+ALL", "A2", "A2+ALL vs A2")]:
            Rt(hp, a, b, c, "secondary")
        if prim:
            for sname, d in [("P6_previously_evaluated", sub["P6_previously_evaluated"])] + list(cond.items()):
                Rt(d, "A2+ACT+CONTENT", "A2", "A2+ACT+CONTENT vs A2", "previously_evaluated" if sname.startswith("P6") else "conditional", subset=sname)
            po = fit_fc(rows, {"A2": A2, "A2+ACT+CONTENT": A2 + G["ACT"] + G["CONTENT"]}, target, "ols")
            Rt(po[po.period != P6], "A2+ACT+CONTENT", "A2", "A2+ACT+CONTENT vs A2", "sensitivity", subset="OLS")


def dependence(res):
    """Pre-specified Holm conversion of the date / team sandwich ratios (normal approximation; ratios < 1 set to 1)."""
    from scipy.stats import norm
    pr = res[(res.hypothesis == "primary") & (res.subset == "historical_pool")].copy()
    for r in ["se_ratio_same_date", "se_ratio_shared_team", "se_ratio_date_or_team"]:
        se = pr.rmse_boot_se * pr[r].where(pr[r] >= 1, 1.0)
        pr["p_" + r[9:]] = 2 * norm.sf(abs(pr.rmse_change_pct / se))
    for c in ["p_same_date", "p_shared_team", "p_date_or_team"]:
        pr[c + "_holm"] = pr.groupby("holm_family")[c].transform(lambda s: fw.holm(s))
    return pr


def credible_event(p, posts):
    """Pre-specified single-window replication (phase2_events definitions unchanged) on the historical pool."""
    test = p[(p.period != P6) & p.slug.isin(set(posts.slug))].sort_values(["slug", "minute"]).reset_index(drop=True)
    po = posts[posts.slug.isin(set(test.slug))]
    po = po[(po.observable_at >= po.tip_utc) & (po.observable_at <= po.final_play_utc)].drop_duplicates(["slug", "uri"])
    sign = np.select([po.sentiment_target.eq("home"), po.sentiment_target.eq("away")], [1, -1], 0)
    po = po.assign(direction=po.avail_direction * sign, minute=po.observable_at.dt.floor("min"))
    out, paths = [], []
    for name, df in [("c_credible_availability", po[po.availability & po.credible_source.fillna(False).astype(bool)]),
                     ("c_fan_availability", po[po.availability & po.source_category.eq("general_fan")]),
                     ("b_potentially_novel_availability", po[po.novelty_class.eq("potentially_novel") & po.availability])]:
        e = df[df.direction != 0].groupby(["slug", "minute"]).direction.sum().reset_index()
        e["direction"] = np.sign(e.direction)
        e = e[e.direction != 0]
        if len(e) < 5:
            continue
        r, pth = pe.summarize(name, test, e, "historical pool; definitions unchanged from Phase 2")
        if name == "c_credible_availability":
            pl1 = [np.nanmean(pe.paths(test, x)[:, pe.K == 1]) for x in pe.placebo_events(test, e, 200)]
            r["placebo_post_1min_mean"] = float(np.nanmean(pl1))
            r["placebo_post_1min_q025"], r["placebo_post_1min_q975"] = map(float, np.nanquantile(pl1, [.025, .975]))
            r["p_placebo_ge_actual_1min"] = float(np.mean(np.array(pl1) >= r["post_1min_mean"]))
        out.append(r)
        paths.append(pth)
    return pd.DataFrame(out), pd.concat(paths) if paths else pd.DataFrame()


def placebo_fc(p, groups):
    """Forward-chained circular-shift placebos: the same monthly folds, features shifted within game (>= 30 min)."""
    res = []
    for name, base, extra, target in groups:
        feats = list(dict.fromkeys((G["TRADE_A2"] if base == "A2" else M2) + G["ALL"]))
        src = p[p.eligible_trading.fillna(False).astype(bool)] if base == "A2" else p
        rows = fw.model_rows(src, feats, [target]).sort_values(["slug", "minute"]).reset_index(drop=True)
        rows = rows[rows.period != P6].reset_index(drop=True)
        base_feats = G["TRADE_A2"] if base == "A2" else (M3 if base == "M3" else M2)

        folds = [m for m in sorted(rows.month.unique()) if rows[rows.month < m].slug.nunique() >= MIN_PRIOR_GAMES]
        # the reference model uses no shifted feature, so (as in rx_framework.placebo_test) it is fitted once per fold
        base_pred = {m: fw.fit_predict(rows[rows.month < m].reset_index(drop=True), rows[rows.month == m].reset_index(drop=True),
                                       base_feats, target, "ridge") for m in folds}

        def run(rr, shift_rng=None):
            preds_b, preds_a, ys = [], [], []
            for m in folds:
                te = rr[rr.month == m].reset_index(drop=True)
                tr = rr[rr.month < m].reset_index(drop=True)
                if shift_rng is not None:
                    tr, te = fw.placebo_shift(tr, extra, shift_rng), fw.placebo_shift(te, extra, shift_rng)
                preds_b.append(base_pred[m])
                preds_a.append(fw.fit_predict(tr, te, base_feats + extra, target, "ridge"))
                ys.append(te[target].to_numpy())
            b, a, y = map(np.concatenate, (preds_b, preds_a, ys))
            return 100 * (np.sqrt(np.mean((a - y) ** 2)) / np.sqrt(np.mean((b - y) ** 2)) - 1)
        actual = run(rows)
        rng = np.random.default_rng(fw.SEED)
        dist = np.array([run(rows, rng) for _ in range(200)])
        res.append({"group": name, "base": base, "target": target, "actual_change_pct": actual, "placebo_mean": dist.mean(),
                    "placebo_q025": np.quantile(dist, .025), "placebo_q975": np.quantile(dist, .975), "placebo_min": dist.min(),
                    "p_placebo_le_actual": float((dist <= actual).mean()), "n_placebo": 200})
        pd.DataFrame(res).to_csv(OUT / f"placebo_{name}_{target}.csv", index=False)
        print(res[-1], flush=True)
    return pd.DataFrame(res)


def rehearsal():
    """Single split dev+val -> test on the 351-game panel with this driver; must equal the logged final results."""
    p = pd.read_parquet(rx.EXT / "data/processed/social/minute_panel.parquet")
    p["role"] = np.where(p.split.isin(["development", "validation"]), "train", "test")
    meta = p.drop_duplicates("slug").set_index("slug")[["game_date", "home", "away"]].rename(columns={"game_date": "game_date_local"})
    allf = list(dict.fromkeys(M2 + G["ALL"]))
    got = []
    for h in fw.HORIZONS:
        rows = fw.model_rows(p, allf, [f"y{h}"])
        pr, _ = ph.fit(rows, ph.price_models(), f"y{h}")
        for hyp, a, b in ph.PRIMARY_PRICE:
            store = []
            ph.record(pr, a, b, hyp, f"{a} vs {b}", "primary", "logodds_change", h, meta, meta.game_date_local, store=store)
            got.append(store[0])
    got = pd.DataFrame(got)
    ref = pd.read_csv(rx.EXT / "results/final/master_final_results.csv")
    m = got.merge(ref, on=["comparison", "target", "horizon"], suffixes=("", "_ref"))
    diff = max(float((m[c] - m[c + "_ref"]).abs().max()) for c in ["rmse_change_pct", "rmse_ci_low", "rmse_ci_high", "p_signflip_rmse"])
    print(f"rehearsal: {len(m)} primary price rows compared; max abs diff {diff:.2e}")
    assert len(m) == 15 and diff < 1e-9


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["rehearsal", "main", "placebo"])
    ap.add_argument("--group", type=int, default=None, help="placebo: run only this group index (parallel processes)")
    a = ap.parse_args()
    assert hashlib.sha256(SPEC.read_bytes()).hexdigest() == SPEC_SHA, "historical spec changed"
    OUT.mkdir(parents=True, exist_ok=True)
    if a.mode == "rehearsal":
        rehearsal()
        return
    p, meta = load()
    dates = meta.game_date_local
    if a.mode == "placebo":
        groups = [("ACT+CONTENT", "A2", G["ACT"] + G["CONTENT"], "rv5"), ("ACT+CONTENT", "A2", G["ACT"] + G["CONTENT"], "vol5"),
                       ("TIMING", "M3", G["TIMING"], "y1"), ("CONTENT", "M3", G["CONTENT"], "y1"), ("ACT", "M2", G["ACT"], "y1"),
                  ("TIMING", "M3", G["TIMING"], "y5"), ("CONTENT", "M3", G["CONTENT"], "y5"), ("ACT", "M2", G["ACT"], "y5")]
        placebo_fc(p, groups if a.group is None else [groups[a.group]])
        return
    trading(p, meta, dates)
    price(p, meta, dates)
    res = ph.adjust(pd.DataFrame(ROWS))
    res.to_csv(OUT / "master_historical_results.csv", index=False)
    dependence(res).to_csv(OUT / "dependence_adjusted_primary.csv", index=False)
    posts = pd.read_parquet(H / "posts_features_hist.parquet")
    ev, paths = credible_event(p, posts)
    ev.to_csv(OUT / "event_studies.csv", index=False)
    paths.to_csv(OUT / "event_paths.csv", index=False)
    print(res[res.hypothesis.isin(["primary", "reference"]) & (res.subset == "historical_pool")][
        ["comparison", "target", "horizon", "n_games", "rmse_change_pct", "rmse_ci_low", "rmse_ci_high", "p_holm", "verdict"]].round(4).to_string(index=False))


if __name__ == "__main__":
    main()
