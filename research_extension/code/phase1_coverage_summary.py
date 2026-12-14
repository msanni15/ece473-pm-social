"""Coverage summary of the expanded dataset by split (data quality only; no forecasting)."""
import json

import numpy as np
import pandas as pd

import rx_common as rx

EXP = rx.EXT / "data/processed/expanded"
OUT = rx.EXT / "results/phase1/dataset"
OUT.mkdir(parents=True, exist_ok=True)

t = pd.read_csv(EXP / "games_eligibility.csv")
audit = pd.read_csv(OUT / "espn_consistency_audit.csv").set_index("slug")
t["espn_official_home_win"] = t.slug.map(audit.espn_home_win)
t["final_price_agrees_with_winner"] = np.where(t.espn_official_home_win.notna(),
                                               (t.final_price_home > .5) == (t.espn_official_home_win == True), np.nan)
t["espn_flag"] = t.slug.map(audit.espn_flag)
t["ingame_posts_retained"] = t.ingame_posts_retained_home + t.ingame_posts_retained_away
t["posts_per_ingame_min"] = t.ingame_posts_retained / t.in_game_minutes
t["volume_per_min"] = t.volume_usd_in_game / t.in_game_minutes
agg = t.groupby("split").agg(
    candidates=("slug", "size"), collected=("collected", "sum"),
    E2_espn=("E2_espn", "sum"), E3_trades=("E3_trades", "sum"), E4_bluesky=("E4_bluesky", "sum"),
    eligible_market=("eligible_market", "sum"), eligible_social=("eligible_social", "sum"),
    first_date=("game_date_local", "min"), last_date=("game_date_local", "max"), dates=("game_date_local", "nunique"),
    core110=("core110_preregistered_test", "sum"))
e = t[t.eligible_social]
agg2 = e.groupby("split").agg(
    in_game_minutes=("in_game_minutes", "sum"), trades_in_game=("n_trades_in_game", "sum"),
    median_price_observed_share=("in_game_price_observed_share", "median"),
    median_volume_usd_per_min=("volume_per_min", "median"), scoring_plays=("n_scoring_plays", "sum"),
    posts_all=("posts_all", "sum"), posts_retained=("posts_retained", "sum"),
    ingame_posts_retained=("ingame_posts_retained", "sum"),
    median_ingame_posts_per_min=("posts_per_ingame_min", "median"),
    ingame_unique_authors_sum=("ingame_unique_authors_retained", "sum"),
    bsky_windows=("bsky_windows", "sum"), bsky_windows_full_at_1min=("bsky_truncated_windows", "sum"),
    bsky_windows_failed=("bsky_failed_windows", "sum"),
    final_price_matches_official_winner=("final_price_agrees_with_winner", "mean"),
    espn_flagged=("espn_flag", "sum"))
summary = agg.join(agg2).reindex(["development", "validation", "test"])
additive = [c for c in summary.columns if not (c.startswith("median") or c.startswith("final_price")
                                               or c in ("first_date", "last_date", "dates"))]
summary.loc["total", additive] = summary[additive].sum()
summary.loc["total", "final_price_matches_official_winner"] = float(e.final_price_agrees_with_winner.mean())
summary.to_csv(OUT / "coverage_by_split.csv")
core = t[t.core110_preregistered_test]
extra = {"core110_collected": int(core.collected.sum()), "core110_eligible_social": int(core.eligible_social.sum()),
         "ineligible": t[~t.eligible_social][["slug", "split", "E2_espn", "E3_trades", "E4_bluesky", "failure_stage",
                                               "failure_reason", "in_game_price_observed_share"]].to_dict("records"),
         "dev_ineligible": sorted(t[(t.split == "development") & ~t.eligible_social].slug),
         "teams_in_eligible": int(pd.concat([e.home, e.away]).nunique()),
         "games_per_team_eligible_min_max": [int(pd.concat([e.home, e.away]).value_counts().min()),
                                             int(pd.concat([e.home, e.away]).value_counts().max())]}
(OUT / "coverage_extra.json").write_text(json.dumps(extra, indent=2, default=str))
print(summary.T.to_string())
print(json.dumps({k: v for k, v in extra.items() if k != "ineligible"}, indent=1))
print(pd.DataFrame(extra["ineligible"]).to_string(index=False))
