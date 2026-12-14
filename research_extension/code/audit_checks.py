"""Quantitative audit of the existing 66-game study (pilot, oct24, nov34).

Writes research_extension/audit/audit_metrics.json and audit tables. Reads only
existing processed/raw files; changes nothing.
"""
import glob
import json
from pathlib import Path

import numpy as np
import pandas as pd

import rx_common as rx

OUT = rx.EXT / "audit"
OUT.mkdir(exist_ok=True)
EXISTING = ["pilot", "oct24", "nov34"]
res = {}

# 1. Post timing --------------------------------------------------------------
rows = []
for c in EXISTING:
    p = rx.posts(c)
    ing = p[(p.sort_at >= p.tip_utc)]
    lag = (ing.indexed_at - ing.created_at).dt.total_seconds()
    moved = ing.observable_at.dt.floor("min") != ing.sort_at.dt.floor("min")
    rows.append({"cohort": c, "posts_after_tip": len(ing),
                 "indexed_minus_created_median_s": float(lag.median()),
                 "indexed_more_than_60s_after_created": int((lag > 60).sum()),
                 "created_after_indexed": int((lag < 0).sum()),
                 "created_after_indexed_by_60s_plus": int((lag < -60).sum()),
                 "minute_changes_under_observable_at": int(moved.sum()),
                 "share_minute_changes": float(moved.mean())})
timing = pd.DataFrame(rows)
timing.to_csv(OUT / "post_timing.csv", index=False)

# 2. Search coverage: truncated / failed windows ------------------------------
status = []
for c in EXISTING:
    slugs = set(rx.games(c).slug)
    for d in rx.COHORTS[c]["raw"]:
        for f in glob.glob(str(d / "nba-*.json")):
            w = json.loads(Path(f).read_text())
            if w.get("slug") in slugs:
                status.append({"cohort": c, "slug": w["slug"], "side": w["side"], "query": w["query"],
                               "status": w["status"], "n": len(w["posts"])})
status = pd.DataFrame(status)
res["search_windows_by_status"] = status.groupby(["cohort", "status"]).size().unstack(fill_value=0).to_dict("index")

# 3. Query recall heterogeneity ------------------------------------------------
q = []
for c in EXISTING:
    p = rx.posts(c)
    g = rx.games(c)
    for _, gm in g.iterrows():
        for side in ("home", "away"):
            team = gm[side]
            query = rx.TEAMS[team][2]
            sub = p[(p.slug == gm.slug) & (p.side == side) & (p.observable_at >= gm.tip_utc)
                    & (p.observable_at < gm.final_play_utc)]
            mins = (gm.final_play_utc - gm.tip_utc).total_seconds() / 60
            q.append({"cohort": c, "slug": gm.slug, "team": team, "query": query,
                      "quoted_full_name": query.startswith('"'), "posts_per_min": len(sub) / mins})
q = pd.DataFrame(q)
q.to_csv(OUT / "query_recall.csv", index=False)
res["posts_per_ingame_min_by_query_type"] = q.groupby("quoted_full_name").posts_per_min.describe().round(3).to_dict("index")
res["share_team_games_with_zero_ingame_posts"] = float((q.posts_per_min == 0).mean())

# 4. Price observation / heavy tails / bounce --------------------------------
panels = pd.concat([rx.market_panel(c) for c in EXISTING], ignore_index=True)
panels = panels.sort_values(["slug", "minute"])
g = panels.groupby("slug")
panels["dlogit"] = g.logit_p.diff()
panels["y1"] = g.logit_p.shift(-1) - panels.logit_p
panels.loc[~g.in_game.shift(-1).fillna(False).astype(bool), "y1"] = np.nan
ing = panels[panels.in_game & panels.y1.notna()].copy()
res["in_game_rows_with_1min_target"] = int(len(ing))
res["share_in_game_minutes_price_observed"] = float(ing.price_observed.mean())
y2 = ing.y1 ** 2
top = y2.sort_values(ascending=False)
res["share_sse_from_top_1pct_rows"] = float(top.iloc[: max(1, len(top) // 100)].sum() / top.sum())
res["share_sse_from_top_0.1pct_rows"] = float(top.iloc[: max(1, len(top) // 1000)].sum() / top.sum())
extreme = (ing.p_home < .05) | (ing.p_home > .95)
res["share_rows_price_outside_5_95"] = float(extreme.mean())
res["share_sse_rows_price_outside_5_95"] = float(y2[extreme].sum() / y2.sum())
res["share_rows_at_logit_clip"] = float(((ing.p_home <= .01) | (ing.p_home >= .99)).mean())
res["share_zero_1min_change"] = float((ing.y1 == 0).mean())
# Lag-1 autocorrelation of 1-minute log-odds changes, within games (bid-ask bounce diagnostic)
ing["dlogit_lag1"] = ing.groupby("slug").dlogit.shift(1)
ac = ing.dropna(subset=["dlogit", "dlogit_lag1"])
res["lag1_autocorr_dlogit_pooled"] = float(np.corrcoef(ac.dlogit, ac.dlogit_lag1)[0, 1])
res["corr_next_change_with_current_change"] = float(np.corrcoef(ing.dropna(subset=["dlogit"]).dlogit,
                                                                ing.dropna(subset=["dlogit"]).y1)[0, 1])
per_game_ac = ac.groupby("slug").apply(lambda d: np.corrcoef(d.dlogit, d.dlogit_lag1)[0, 1])
res["games_with_negative_lag1_autocorr"] = f"{int((per_game_ac < 0).sum())}/{len(per_game_ac)}"

# 5. Selection and dependence ---------------------------------------------------
gall = pd.concat([rx.games(c) for c in EXISTING], ignore_index=True)
res["games"] = int(len(gall))
res["dates"] = int(gall.game_date_local.nunique())
teams = pd.concat([gall.home, gall.away])
res["distinct_teams"] = int(teams.nunique())
res["games_per_team_max"] = int(teams.value_counts().max())
res["polymarket_listed_volume_median_by_cohort"] = gall.groupby("cohort").volume.median().round(0).to_dict()
res["tip_hour_utc_by_cohort"] = gall.assign(h=gall.game_start_utc.dt.hour).groupby("cohort").h.describe()[["min", "50%", "max"]].to_dict("index")

# 6. Power: minimum detectable effect from existing bootstrap intervals -------
cmp_ = pd.read_csv(rx.P / "final_replication/heldout_comparisons.csv")
sel = cmp_[(cmp_.timing == "pilot_sort_time") & (cmp_.estimator == "ridge")]
mde = []
for _, r in sel.iterrows():
    se = (r.game_bootstrap_high_pct - r.game_bootstrap_low_pct) / (2 * 1.96)
    mde.append({"task": r.task, "h": r.horizon_min, "model": r.model, "vs": r.vs, "change_pct": r.rmse_change_pct,
                "boot_se_pct": se, "mde_80pct_power_pct": 2.80 * se})
mde = pd.DataFrame(mde)
mde.to_csv(OUT / "power_mde_original.csv", index=False)

(OUT / "audit_metrics.json").write_text(json.dumps(res, indent=2, default=str))
print(json.dumps(res, indent=2, default=str))
print(timing.to_string(index=False))
print(mde.round(3).to_string(index=False))
