"""Ablations: what each Courtside component adds, measured on the development season (2024-25).

    python product/eval/ablations.py

Each ablation removes one component and reports how the ledger a user would see changes:
  A1 no repeat grouping   alerts per distinct news item (posts / clusters) for posts carrying a claim
  A2 no player queries    share of social-first events still found using team queries only
  A3 no social layer      warning time lost: median and total minutes of social lead on social-first events
  A4 no relevance filter  posts a user would wade through: all collected vs relevance-passing
  A5 no market layer      share of change events for which no price move can be shown (no market / stale)
  A6 no wallet layer      share of events where pre-report taker flow pointed the way of the news (signal lost)
Uses only development-season files; outputs $COURTSIDE_DATA/eval/ablations.json.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("COURTSIDE_DATA", ROOT / "product" / "data_private"))
DEV = "2024-25"


def read(table, season=None):
    files = sorted((DATA / table).rglob("*.csv.gz")) if (DATA / table).exists() else []
    if season:   # shards live in <table>/<platform>/<season>/, which also holds posts that failed relevance
        files = [f for f in files if f.parent.name == season]
    return pd.concat([pd.read_csv(f, dtype=str) for f in files], ignore_index=True) if files else pd.DataFrame()


def main():
    games = pd.read_csv(DATA / "reference" / "games.csv", dtype=str)
    # Select by season shard, not by game_id: posts that fail the relevance rule have no game_id, so filtering on
    # game_id would drop exactly the posts A4 needs to count.
    posts = read("social_posts", DEV)
    mv_path = DATA / "results" / "development" / "event_moves.csv"
    try:
        mv = pd.read_csv(mv_path) if mv_path.exists() else pd.DataFrame()
    except pd.errors.EmptyDataError:
        mv = pd.DataFrame()
    res = {"season": DEV}
    if len(posts):
        rel = posts[posts.relevance_pass.str.lower() == "true"].drop_duplicates("post_id")
        claims = rel[rel.availability_claim != "none"]
        res["A1_no_repeat_grouping"] = {"claim_posts": int(len(claims)), "distinct_news_items": int(claims.cluster_id.nunique()),
                                        "alerts_per_news_item": float(len(claims) / max(claims.cluster_id.nunique(), 1))}
        res["A4_no_relevance_filter"] = {"collected_posts": int(posts.post_id.nunique()), "relevant_posts": int(len(rel)),
                                         "share_relevant": float(len(rel) / max(posts.post_id.nunique(), 1))}
        first = (posts[posts.relevance_pass.str.lower() == "true"].groupby(["claim_player_id", "game_id"])
                 .apply(lambda g: set(g.query_type)))
        team_only = first.map(lambda q: "team" in q).mean() if len(first) else np.nan
        res["A2_no_player_queries"] = {"share_of_claimed_player_games_found_by_team_queries": float(team_only)}
    else:
        res["social"] = "no social_posts for the development season yet (Misimi's collectors)"
    if len(mv):
        sf = mv[mv.social_first]
        res["A3_no_social_layer"] = {"social_first_events": int(len(sf)), "events": int(len(mv)),
                                     "median_warning_min_lost": float(sf.lead_min.median()) if len(sf) else None,
                                     "total_warning_hours_lost": float(sf.lead_min.sum() / 60) if len(sf) else 0.0}
        res["A5_no_market_layer"] = {"share_events_without_price_move": float(mv.post.isna().mean())}
        if "lp_loss_usd" in mv:
            lp = mv.lp_loss_usd.dropna()
            res["A6_no_wallet_layer"] = {"events_with_flow": int(len(lp)),
                                         "share_flow_positioned_for_news": float((lp > 0).mean()) if len(lp) else None}
    else:
        res["moves"] = "run stats/run_analysis.py --role development first"
    out = DATA / "eval"
    out.mkdir(parents=True, exist_ok=True)
    (out / "ablations.json").write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
