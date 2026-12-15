"""Build the historical replication datasets from the per-game collections (config/historical_replication_spec.json).

Data preparation only: eligibility (frozen E1-E4), samples, game-level social coverage, post features and the minute
panel, all with the FROZEN functions (rx_data.std_posts_game / social_minutes / std_coverage, rx_framework.build_panel,
build_social_posts.classify / novelty / author_table / fetch_profiles, phase2_features.minute_features /
trading_features). No forecasting model is fitted here.

Private outputs (git-ignored): data/historical/processed/{eligibility.csv, posts_features_hist.parquet,
    authors_hist.parquet, minute_panel_hist.parquet, posts_std_hist.parquet, windows_std_hist.parquet}
Public aggregate outputs: results/historical/{eligibility_summary.csv, coverage_by_period.csv, exclusions.csv,
    attention_distribution.csv, build_summary.json}
    .venv/bin/python code/historical_build.py [--max-games N]   (N only for pipeline testing)
"""
import argparse
import hashlib
import json

import numpy as np
import pandas as pd

import rx_common as rx
import rx_data as dd
import rx_framework as fw
import build_social_posts as bsp
import phase2_features as pf
import historical_collect as hc

SPEC = rx.EXT / "config/historical_replication_spec.json"
SPEC_SHA = "c613dbc4766fe18738f74f5d92abbc9a9c1bb2ac0521efb6d583da49c50c24de"
H = rx.EXT / "data/historical"
OUT = H / "processed"
PUB = rx.EXT / "results/historical"
dd.RAW_STD = H / "raw/bluesky"            # frozen loaders read the historical Bluesky caches


def _hist_candidates():
    c = pd.read_csv(hc.CAND)
    c = c[c.exclusion.isna()].copy()
    c["game_start_utc"] = rx.utc(c.game_start_utc)
    return c


dd.candidates = _hist_candidates           # frozen classify/novelty look up home/away through dd.candidates()


def status(slug, kind):
    p = OUT / "per_game" / slug / f"status_{kind}.json"
    return json.loads(p.read_text()) if p.exists() else None


def eligibility():
    c = pd.read_csv(hc.CAND)
    rows = []
    for r in c.itertuples():
        row = {"slug": r.slug if isinstance(r.slug, str) else f"cand-{r.condition_id[:10]}", "condition_id": r.condition_id,
               "period": r.period if isinstance(r.slug, str) else None, "game_type": getattr(r, "game_type", None),
               "game_date_local": r.game_date_local, "home": getattr(r, "home", None), "away": getattr(r, "away", None),
               "game_start_utc": getattr(r, "game_start_utc", None), "collection_order": r.collection_order,
               "candidate_exclusion": r.exclusion if isinstance(r.exclusion, str) else ""}
        row["E1_market"] = row["candidate_exclusion"] == ""
        sm = status(row["slug"], "market") if row["E1_market"] else None
        ss = status(row["slug"], "social") if row["E1_market"] else None
        row["market_attempted"] = sm is not None
        row["market_collected"] = bool(sm and sm.get("complete"))
        row["market_failure"] = "" if not sm or sm.get("complete") else f"{sm.get('stage')}: {str(sm.get('reason'))[:80]}"
        for k in ("tip_utc", "final_play_utc", "share_plays_with_wallclock", "espn_inside_window", "in_game_minutes",
                  "in_game_price_observed_share", "n_trades_in_game", "volume_usd_in_game", "final_price_home", "home_win",
                  "trades_wrong_market", "trades_unknown_asset", "chain_covers_window_start", "chain_reached_market_start"):
            row[k] = sm.get(k) if sm else None
        row["E2_espn"] = bool(sm) and hc.market_eligible({**sm, "in_game_price_observed_share": 1, "trades_wrong_market": 0,
                                                          "trades_unknown_asset": 0}) if sm else False
        row["E3_trades"] = bool(sm and sm.get("complete") and sm.get("trades_wrong_market") == 0
                                and sm.get("trades_unknown_asset") == 0 and (sm.get("in_game_price_observed_share") or 0) >= .80)
        row["social_attempted"] = ss is not None
        row["social_collected"] = bool(ss and ss.get("complete"))
        row["E4_bluesky"] = bool(ss and ss.get("complete") and ss.get("bsky_failed_windows", 1) == 0)
        row["bsky_truncated_windows"] = ss.get("bsky_truncated_windows") if ss else None
        rows.append(row)
    t = pd.DataFrame(rows)
    t["eligible_market"] = t.E1_market & t.E2_espn & t.E3_trades
    t["eligible_social"] = t.eligible_market & t.E4_bluesky
    t["eligible_trading"] = t.eligible_social & t.chain_covers_window_start.fillna(False).astype(bool)
    t["final_price_agrees_with_winner"] = np.where(t.home_win.notna(), (t.final_price_home > .5) == (t.home_win == 1), np.nan)
    return t


def assemble(t, max_games=None):
    keep = t[t.eligible_social].sort_values("collection_order")
    if max_games:
        keep = keep.head(max_games)
    markets, plays, posts, wins = [], [], [], []
    for r in keep.itertuples():
        d = OUT / "per_game" / r.slug
        markets.append(pd.read_parquet(d / "market_minute.parquet"))
        plays.append(pd.read_parquet(d / "plays.parquet"))
        p, w = dd.std_posts_game(r.slug, r.home, r.away)
        if len(p):
            posts.append(p.assign(tip_utc=pd.Timestamp(r.tip_utc), final_play_utc=pd.Timestamp(r.final_play_utc)))
        wins.append(w)
    m = pd.concat(markets, ignore_index=True)
    ev = pd.concat(plays, ignore_index=True)
    p = pd.concat(posts, ignore_index=True) if posts else pd.DataFrame()
    w = pd.concat(wins, ignore_index=True)
    return keep, m, ev, p, w


def post_features(p, ev, info):
    """build_social_posts.main logic on historical retained posts (frozen functions)."""
    p = p[p.retained].copy()
    p["split"] = p.slug.map(info.period)
    bsp.fetch_profiles(sorted(p.author_did.dropna().unique()))
    authors = bsp.author_table(p)
    c = bsp.classify(p, ev)
    c = bsp.novelty(c, ev)
    c = c.merge(authors[["author_did", "source_role", "source_category", "source_role_confidence", "credible_source",
                         "verified_now", "account_created_at"]], on="author_did", how="left")
    c["account_age_days_at_post"] = (c.observable_at - rx.utc(c.account_created_at)).dt.total_seconds() / 86400
    tips = c.groupby("slug").tip_utc.first().sort_values()
    c["game_order"] = c.slug.map({s: i for i, s in enumerate(tips.index)})
    c["author_prior_games"] = c.groupby("author_did").game_order.rank(method="dense").astype(int) - 1
    c["rules_version"] = bsp.VERSION
    return c, authors


def panel(keep, m, p, w, c):
    info = keep.set_index("slug")
    m = m.copy()
    m["minute"] = rx.utc(m.minute)
    m["game_start_utc"] = m.slug.map(info.game_start_utc).pipe(rx.utc)
    for col in ("espn_wp_home", "p_home", "logit_p", "p_last", "p_vwap", "p_med5"):   # typing only (all-missing columns arrive as object)
        if col in m:
            m[col] = pd.to_numeric(m[col], errors="coerce")
    std = p[p.retained] if len(p) else p
    cov = dd.std_coverage(w, m[["slug", "minute"]])
    act = dd.social_minutes(std, m, "observable_at", cov)
    pan = fw.build_panel(m, act)
    feats = pf.minute_features(c, pan[["slug", "minute"]])
    pan = pan.merge(feats, on=["slug", "minute"], how="left", validate="one_to_one")
    pan = pf.trading_features(pan)
    pan["split"] = pan.slug.map(info.period)
    pan["period"] = pan.split
    pan["game_type"] = pan.slug.map(info.game_type)
    pan["game_date"] = pan.slug.map(info.game_date_local)
    pan["home"], pan["away"] = pan.slug.map(info.home), pan.slug.map(info.away)
    pan["cohort"] = pan.split
    pan["eligible_trading"] = pan.slug.map(info.eligible_trading)
    return pan


def attention(keep, p):
    """Game-level relevant (retained) posts observable between ESPN's first and last play."""
    if len(p):
        r = p[p.retained]
        ing = r[(r.observable_at >= r.tip_utc) & (r.observable_at <= r.final_play_utc)]
        n = ing.drop_duplicates(["slug", "uri"]).groupby("slug").size()
    else:
        n = pd.Series(dtype=int)
    a = keep[["slug", "period", "game_type"]].copy()
    a["ingame_relevant_posts"] = a.slug.map(n).fillna(0).astype(int)
    a["attention_group"] = pd.cut(a.ingame_relevant_posts, [-1, 0, 9, 49, np.inf], labels=["zero", "low (1-9)", "medium (10-49)", "high (>=50)"])
    for k in (1, 5, 10, 25, 50):
        a[f"ge{k}"] = a.ingame_relevant_posts >= k
    return a


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-games", type=int, default=None)
    a = ap.parse_args()
    assert hashlib.sha256(SPEC.read_bytes()).hexdigest() == SPEC_SHA, "historical spec changed"
    PUB.mkdir(parents=True, exist_ok=True)
    t = eligibility()
    tag = "" if a.max_games is None else f"_test{a.max_games}"
    t.to_csv(OUT / f"eligibility{tag}.csv", index=False)
    keep, m, ev, p, w = assemble(t, a.max_games)
    info = keep.set_index("slug")
    c, authors = post_features(p, ev, info)
    pan = panel(keep, m, p, w, c)
    att = attention(keep, p)
    pan["ingame_relevant_posts_game"] = pan.slug.map(att.set_index("slug").ingame_relevant_posts)
    p.to_parquet(OUT / f"posts_std_hist{tag}.parquet", index=False)
    w.to_parquet(OUT / f"windows_std_hist{tag}.parquet", index=False)
    c.to_parquet(OUT / f"posts_features_hist{tag}.parquet", index=False)
    authors.to_parquet(OUT / f"authors_hist{tag}.parquet", index=False)
    pan.to_parquet(OUT / f"minute_panel_hist{tag}.parquet", index=False)
    att.to_csv(OUT / f"attention{tag}.csv", index=False)
    if a.max_games is None:
        write_public(t, att, p, c, pan)
    print("games", pan.slug.nunique(), "rows", len(pan), "in-game", int(pan.in_game.sum()), "posts retained", int(p.retained.sum()) if len(p) else 0)


def write_public(t, att, p, c, pan):
    valid = t[t.E1_market]
    summ = valid.groupby("period").agg(candidates=("slug", "size"), market_attempted=("market_attempted", "sum"),
                                       market_collected=("market_collected", "sum"), E2_espn=("E2_espn", "sum"),
                                       E3_trades=("E3_trades", "sum"), eligible_market=("eligible_market", "sum"),
                                       social_attempted=("social_attempted", "sum"), eligible_social=("eligible_social", "sum"),
                                       eligible_trading=("eligible_trading", "sum")).reset_index()
    summ.to_csv(PUB / "eligibility_summary.csv", index=False)
    pd.concat([t[~t.E1_market].candidate_exclusion.str[:70].value_counts().rename("n").reset_index().assign(stage="E1/candidate"),
               valid[valid.market_attempted & ~valid.market_collected].market_failure.str[:70].value_counts().rename("n").reset_index().assign(stage="market collection"),
               pd.DataFrame({"index": ["E2 fail", "E3 fail (<80% in-game minutes with a trade or identity check)", "E4 fail (failed Bluesky window)"],
                             "n": [int((valid.market_collected & ~valid.E2_espn).sum()), int((valid.market_collected & valid.E2_espn & ~valid.E3_trades).sum()),
                                   int((valid.eligible_market & valid.social_collected & ~valid.E4_bluesky).sum())], "stage": "eligibility"})]).to_csv(PUB / "exclusions.csv", index=False)
    cov = att.groupby("period").agg(games=("slug", "size"), zero_post_games=("ingame_relevant_posts", lambda s: int((s == 0).sum())),
                                     median_posts=("ingame_relevant_posts", "median"), mean_posts=("ingame_relevant_posts", "mean"),
                                     **{f"ge{k}": (f"ge{k}", "sum") for k in (1, 5, 10, 25, 50)}).reset_index()
    cov.to_csv(PUB / "coverage_by_period.csv", index=False)
    att.groupby(["period", "attention_group"], observed=False).size().rename("games").reset_index().to_csv(PUB / "attention_distribution.csv", index=False)
    (PUB / "build_summary.json").write_text(json.dumps({
        "built_utc": pd.Timestamp.now(tz="UTC").isoformat(), "spec_sha256": SPEC_SHA,
        "games_eligible_social": int(t.eligible_social.sum()), "games_eligible_trading": int(t.eligible_trading.sum()),
        "posts_retrieved": int(len(p)), "posts_retained": int(p.retained.sum()) if len(p) else 0,
        "authors_retained": int(c.author_did.nunique()), "panel_rows": int(len(pan)), "in_game_minutes": int(pan.in_game.sum())}, indent=1))


if __name__ == "__main__":
    main()
