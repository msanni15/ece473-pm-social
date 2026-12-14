"""Task 3/4: combine per-game collections, apply frozen eligibility, write the split manifest.

Computes data-quality and coverage statistics only. No forecasting outcome is computed
here for any game. Outputs (research_extension/data/processed/expanded/):
    games_eligibility.csv       one row per candidate game: checks, eligibility, split
    split_manifest.csv/.json    frozen game-level split (sha256 recorded in the log)
    market_minute.parquet       trade-only minute panel (all collected games)
    events.parquet              ESPN plays
    trades.parquet              Polymarket trades
    bluesky_posts_std.parquet   post-level standardized Bluesky data (all retrieved posts)
    bluesky_windows_std.parquet query-window status table
    ref_prices_v2.parquet       Polymarket v2 300 s reference prices
"""
import hashlib
import json

import numpy as np
import pandas as pd

import rx_common as rx
import rx_data as dd

EXP = dd.EXP
CFG = json.loads((rx.EXT / "config/phase1_config.json").read_text())
CORE110 = set(pd.read_csv(rx.EXT / "data/processed/fresh_holdout/selected_games.csv").slug)
DEV = set(dd.original_games().slug)


def main():
    cand = dd.candidates()
    rows, markets, plays, trades, posts, wins, refs = [], [], [], [], [], [], []
    for g in cand.itertuples():
        d = EXP / "per_game" / g.slug
        st = json.loads((d / "status.json").read_text()) if (d / "status.json").exists() else {"complete": False, "stage": "not_attempted"}
        r = {"slug": g.slug, "game_date_local": g.game_date_local, "home": g.home, "away": g.away,
             "game_start_utc": g.game_start_utc, "listed_volume_usd": g.volume,
             "market_exclusion": g.exclusion if isinstance(g.exclusion, str) else "",
             "collected": bool(st.get("complete")), "failure_stage": st.get("stage", ""),
             "failure_reason": st.get("reason", "")}
        for k in ("tip_utc", "final_play_utc", "final_score", "home_win", "share_plays_with_wallclock",
                  "espn_inside_window", "n_scoring_plays", "in_game_minutes", "in_game_price_observed_share",
                  "n_trades_in_game", "volume_usd_in_game", "final_price_home", "trades_wrong_market",
                  "trades_unknown_asset", "bsky_windows", "bsky_failed_windows", "bsky_truncated_windows"):
            r[k] = st.get(k)
        if st.get("complete"):
            markets.append(pd.read_parquet(d / "market_minute.parquet"))
            plays.append(pd.read_parquet(d / "plays.parquet"))
            trades.append(pd.read_parquet(d / "trades.parquet"))
            ref = pd.read_parquet(d / "ref_prices.parquet")
            if len(ref):
                refs.append(ref)
            p, w = dd.std_posts_game(g.slug, g.home, g.away)
            if len(p):
                p = p.assign(tip_utc=pd.Timestamp(st["tip_utc"]), final_play_utc=pd.Timestamp(st["final_play_utc"]))
                ing = p[(p.observable_at >= p.tip_utc) & (p.observable_at <= p.final_play_utc)]
                r["posts_all"] = int(len(p))
                r["posts_retained"] = int(p.retained.sum())
                r["ingame_posts_retained_home"] = int(((ing.side == "home") & ing.retained).sum())
                r["ingame_posts_retained_away"] = int(((ing.side == "away") & ing.retained).sum())
                r["ingame_unique_authors_retained"] = int(ing[ing.retained].author_did.nunique())
                posts.append(p)
            wins.append(w)
        rows.append(r)
    t = pd.DataFrame(rows)
    # Frozen eligibility (config/phase1_config.json)
    t["E1_market"] = t.market_exclusion == ""
    t["E2_espn"] = t.collected & (t.share_plays_with_wallclock.fillna(0) >= .95) & t.espn_inside_window.fillna(False).astype(bool)
    t["E3_trades"] = (t.collected & (t.trades_wrong_market.fillna(1) == 0) & (t.trades_unknown_asset.fillna(1) == 0)
                      & (t.in_game_price_observed_share.fillna(0) >= .80))
    t["E4_bluesky"] = t.collected & (t.bsky_failed_windows.fillna(1) == 0)
    t["eligible_market"] = t.E1_market & t.E2_espn & t.E3_trades
    t["eligible_social"] = t.eligible_market & t.E4_bluesky
    t["final_price_agrees_with_winner"] = np.where(t.home_win.notna(),
                                                  (t.final_price_home > .5) == (t.home_win == 1), np.nan)
    t["split"] = np.select([t.slug.isin(DEV), t.game_date_local <= "2026-11-10"], ["development", "validation"], "test")
    t["core110_preregistered_test"] = t.slug.isin(CORE110)
    t.to_csv(EXP / "games_eligibility.csv", index=False)

    man = t[["slug", "game_date_local", "game_start_utc", "home", "away", "split", "core110_preregistered_test",
             "eligible_market", "eligible_social"]].sort_values(["game_start_utc", "slug"])
    man.to_csv(EXP / "split_manifest.csv", index=False)
    sha = hashlib.sha256((EXP / "split_manifest.csv").read_bytes()).hexdigest()
    summary = man.groupby("split").agg(games=("slug", "size"), eligible_market=("eligible_market", "sum"),
                                       eligible_social=("eligible_social", "sum"),
                                       first_date=("game_date_local", "min"), last_date=("game_date_local", "max"),
                                       dates=("game_date_local", "nunique")).reset_index()
    (EXP / "split_manifest.json").write_text(json.dumps({
        "sha256_split_manifest_csv": sha, "created_utc": pd.Timestamp.now(tz="UTC").isoformat(),
        "rule": CFG["split"], "summary": summary.to_dict("records"),
        "core110_in_test": int(man.core110_preregistered_test.sum()),
        "status": "Frozen before any model is scored on validation or test games."}, indent=2, default=str))

    pd.concat(markets, ignore_index=True).to_parquet(EXP / "market_minute.parquet", index=False)
    pd.concat(plays, ignore_index=True).to_parquet(EXP / "events.parquet", index=False)
    pd.concat(trades, ignore_index=True).to_parquet(EXP / "trades.parquet", index=False)
    pd.concat(posts, ignore_index=True).to_parquet(EXP / "bluesky_posts_std.parquet", index=False)
    pd.concat(wins, ignore_index=True).to_parquet(EXP / "bluesky_windows_std.parquet", index=False)
    if refs:
        pd.concat(refs, ignore_index=True).to_parquet(EXP / "ref_prices_v2.parquet", index=False)
    print(summary.to_string(index=False))
    print("collected", int(t.collected.sum()), "of", len(t), "| eligible_market", int(t.eligible_market.sum()),
          "| eligible_social", int(t.eligible_social.sum()), "| manifest sha256", sha)
    print("ineligible reasons:\n", t[~t.eligible_social][["slug", "split", "E2_espn", "E3_trades", "E4_bluesky",
                                                           "failure_stage", "in_game_price_observed_share"]].to_string(index=False))


if __name__ == "__main__":
    main()
