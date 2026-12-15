"""Pre-specified sensitivity: social features from ALL retrieved standardized posts (not only relevance-retained).

Uses the frozen functions unchanged (build_social_posts.classify/novelty/author_table/fetch_profiles and
phase2_features.minute_features/trading_features); only the input post set differs.
Output: data/processed/social/minute_panel_allposts.parquet (then evaluated by phase3_holdout.py --panel ...).
"""
import numpy as np
import pandas as pd

import rx_common as rx
import rx_data as dd
import rx_framework as fw
import build_social_posts as bsp
import phase2_features as pf

OUT = rx.EXT / "data/processed/social"


def main():
    man = pd.read_csv(dd.EXP / "split_manifest.csv").set_index("slug")
    p = pd.read_parquet(dd.EXP / "bluesky_posts_std.parquet")
    p = p[p.slug.map(man.eligible_social).fillna(False).astype(bool)].copy()       # ALL retrieved posts
    p["split"] = p.slug.map(man.split)
    plays = pd.read_parquet(dd.EXP / "events.parquet")
    print("all retrieved posts", len(p), "authors", p.author_did.nunique(), flush=True)
    bsp.fetch_profiles(sorted(p.author_did.dropna().unique()))
    authors = bsp.author_table(p)
    c = bsp.novelty(bsp.classify(p, plays), plays)
    c = c.merge(authors[["author_did", "source_role", "source_category", "source_role_confidence", "credible_source",
                         "verified_now", "account_created_at"]], on="author_did", how="left")
    c.to_parquet(OUT / "posts_features_allposts.parquet", index=False)
    keep = set(man.index[man.eligible_social])
    m = pd.read_parquet(dd.EXP / "market_minute.parquet")
    m = m[m.slug.isin(keep)].copy()
    m["minute"] = rx.utc(m.minute)
    m["game_start_utc"] = m.slug.map(dd.candidates().set_index("slug").game_start_utc)
    wins = pd.read_parquet(dd.EXP / "bluesky_windows_std.parquet")
    cov = dd.std_coverage(wins[wins.slug.isin(keep)], m[["slug", "minute"]])
    act = dd.social_minutes(p, m, "observable_at", cov)
    panel = fw.build_panel(m, act)
    panel = panel.merge(pf.minute_features(c, panel[["slug", "minute"]]), on=["slug", "minute"], how="left", validate="one_to_one")
    panel = pf.trading_features(panel)
    info = man.loc[sorted(keep)]
    panel["split"] = panel.slug.map(info.split)
    panel["game_date"] = panel.slug.map(info.game_date_local)
    panel["home"], panel["away"] = panel.slug.map(info.home), panel.slug.map(info.away)
    panel["cohort"] = panel.split
    panel.to_parquet(OUT / "minute_panel_allposts.parquet", index=False)
    print("panel rows", len(panel), "games", panel.slug.nunique())


if __name__ == "__main__":
    main()
