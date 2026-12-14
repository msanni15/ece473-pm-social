"""Task 5: benchmark models M0-M3 on the corrected dataset, development -> validation ONLY.

Corrected dataset: trade-only last-trade prices, exact game boundaries, standardized
Bluesky queries with the uniform relevance rule, observable_at = max(created, indexed).
Test games are never loaded for modelling here (asserted).

Also investigates the effect of sample size without new social-media information:
(a) training on 8 / 32 / 66 development games, evaluated on the same validation games;
(b) uncertainty of the validation comparison versus the original 34-game test.
"""
import json

import numpy as np
import pandas as pd

import rx_common as rx
import rx_data as dd
import rx_framework as fw

EXP = dd.EXP
OUT = rx.EXT / "results/phase1/benchmarks"
OUT.mkdir(parents=True, exist_ok=True)
FEATS = fw.MARKET + fw.GAME + fw.BSKY_ORIG
PAIRS = [("M1", "M0"), ("M2", "M0"), ("M2", "M1"), ("M3", "M2")]


def corrected_panel(splits=("development", "validation"), include_low_trade=False, retained_only=True,
                    exclude_espn_flagged=False):
    man = pd.read_csv(EXP / "split_manifest.csv")
    if exclude_espn_flagged:  # sensitivity: drop games flagged by espn_consistency_audit.py
        flag = pd.read_csv(rx.EXT / "results/phase1/dataset/espn_consistency_audit.csv").set_index("slug").espn_flag
        man = man[~man.slug.map(flag).fillna(False).astype(bool)]
    elig = pd.read_csv(EXP / "games_eligibility.csv").set_index("slug")
    ok = man.eligible_social
    if include_low_trade:  # sensitivity: also games failing only the E3 trade-coverage rule
        e = elig.loc[man.slug]
        ok = ok | (e.E1_market & e.E2_espn & e.E4_bluesky & e.collected
                   & (e.trades_wrong_market == 0) & (e.trades_unknown_asset == 0)).to_numpy()
    keep = man[man.split.isin(splits) & ok]
    assert not keep.split.eq("test").any(), "test games must not be modelled in Phase 1"
    slugs = set(keep.slug)
    m = pd.read_parquet(EXP / "market_minute.parquet")
    m = m[m.slug.isin(slugs)].copy()
    m["minute"] = rx.utc(m.minute)
    m["game_start_utc"] = m.slug.map(dd.candidates().set_index("slug").game_start_utc)
    posts = pd.read_parquet(EXP / "bluesky_posts_std.parquet")
    posts = posts[posts.slug.isin(slugs) & (posts.retained if retained_only else True)]
    wins = pd.read_parquet(EXP / "bluesky_windows_std.parquet")
    wins = wins[wins.slug.isin(slugs)]
    cov = dd.std_coverage(wins, m[["slug", "minute"]])
    soc = dd.social_minutes(posts, m, "observable_at", cov)
    panel = fw.build_panel(m, soc)
    info = keep.set_index("slug")
    panel["split"] = panel.slug.map(info.split)
    panel["game_date"] = panel.slug.map(info.game_date_local)
    panel["cohort"] = panel.slug.map(dd.original_games().set_index("slug").cohort).fillna("validation")
    return panel, keep


def run():
    panel, keep = corrected_panel()
    dates = keep.set_index("slug").game_date_local
    rows, desc = [], []
    for h in fw.HORIZONS:
        r = fw.model_rows(panel, FEATS, [f"y{h}"])
        dev, val = r[r.split == "development"], r[r.split == "validation"]
        for est in ("ridge", "ols"):
            pr = fw.predict_models(dev, val, fw.MODELS, f"y{h}", est)
            for a, b in PAIRS:
                rows.append(fw.compare(pr, a, b, dates, {"analysis": "dev66->validation", "horizon": h,
                                                         "estimator": est, "n_train_games": dev.slug.nunique(),
                                                         "n_train_rows": len(dev)}))
            if est == "ridge":
                pr.to_parquet(OUT / f"validation_predictions_h{h}.parquet", index=False)
        # (a) training-set size, ridge
        for name, coh in {"train_pilot8": ["pilot"], "train_pilot+oct32": ["pilot", "oct24"],
                          "train_dev66": ["pilot", "oct24", "nov34"]}.items():
            tr = dev[dev.cohort.isin(coh)]
            pr = fw.predict_models(tr, val, fw.MODELS, f"y{h}")
            for a, b in [("M2", "M0"), ("M3", "M2")]:
                rows.append(fw.compare(pr, a, b, dates, {"analysis": f"sample_size:{name}", "horizon": h,
                                                         "estimator": "ridge", "n_train_games": tr.slug.nunique(),
                                                         "n_train_rows": len(tr)}))
        for sp, d in (("development", dev), ("validation", val)):
            desc.append({"horizon": h, "split": sp, "games": d.slug.nunique(), "rows": len(d),
                         "dates": d.game_date.nunique(), "mean_abs_target": float(d[f"y{h}"].abs().mean()),
                         "share_zero_target": float((d[f"y{h}"] == 0).mean()),
                         "posts_per_row_home": float(d.posts_home.mean()), "posts_per_row_away": float(d.posts_away.mean()),
                         "share_rows_any_post": float(((d.posts_home + d.posts_away) > 0).mean())})
    # Pre-specified sensitivities (ridge): include games failing only E3; all retrieved posts
    for name, kw in {"sens:include_low_trade_coverage_games": {"include_low_trade": True},
                     "sens:all_retrieved_posts_no_relevance_rule": {"retained_only": False},
                     "sens:exclude_espn_flagged_games": {"exclude_espn_flagged": True}}.items():
        p2, k2 = corrected_panel(**kw)
        d2 = k2.set_index("slug").game_date_local
        for h in fw.HORIZONS:
            r = fw.model_rows(p2, FEATS, [f"y{h}"])
            dev, val = r[r.split == "development"], r[r.split == "validation"]
            pr = fw.predict_models(dev, val, fw.MODELS, f"y{h}")
            for a, b in PAIRS:
                rows.append(fw.compare(pr, a, b, d2, {"analysis": name, "horizon": h, "estimator": "ridge",
                                                      "n_train_games": dev.slug.nunique(), "n_train_rows": len(dev)}))
    res = pd.DataFrame(rows)
    # Holm within the declared family: M3 vs M2 (Bluesky increment), ridge, 3 horizons
    fam = (res.analysis == "dev66->validation") & (res.estimator == "ridge") & (res.model == "M3") & (res.vs == "M2")
    res.loc[fam, "p_holm_bluesky_family"] = fw.holm(res.loc[fam, "p_signflip_rmse"])
    res.to_csv(OUT / "benchmark_comparisons.csv", index=False)
    pd.DataFrame(desc).to_csv(OUT / "benchmark_sample_description.csv", index=False)
    # absolute errors per model (pooled), primary analysis
    abs_rows = []
    for h in fw.HORIZONS:
        pr = pd.read_parquet(OUT / f"validation_predictions_h{h}.parquet")
        for mdl in fw.MODELS:
            e = pr[mdl] - pr.y
            abs_rows.append({"horizon": h, "model": mdl, "rmse": float(np.sqrt(np.mean(e ** 2))),
                             "mae": float(np.mean(np.abs(e))), "n_rows": len(pr), "n_games": pr.slug.nunique()})
    pd.DataFrame(abs_rows).to_csv(OUT / "benchmark_absolute_errors.csv", index=False)
    show = res[(res.analysis == "dev66->validation") & (res.estimator == "ridge")]
    print(show[["horizon", "model", "vs", "n_rows", "n_games", "rmse_change_pct", "rmse_ci_low", "rmse_ci_high",
                "p_signflip_rmse", "mae_change_pct", "games_improved"]].round(3).to_string(index=False))
    print(res[res.analysis.str.startswith("sample_size")][["analysis", "horizon", "model", "vs", "n_train_games",
          "rmse_change_pct", "rmse_ci_low", "rmse_ci_high"]].round(3).to_string(index=False))
    print(pd.DataFrame(desc).round(3).to_string(index=False))


if __name__ == "__main__":
    run()
