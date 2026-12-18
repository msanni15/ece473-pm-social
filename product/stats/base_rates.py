"""Official-layer base rates by season (descriptive; no prices, so independent of the pre-registered tests).

    python product/stats/base_rates.py

For every (game, team, player) seen in pre-tipoff injury reports:
  * first status, final status (last pre-tipoff report) and number of changes;
  * a reversal = the status moved one way and later back (e.g. questionable -> out -> questionable/available);
  * lateness = time from the final change to tipoff.
Outputs $COURTSIDE_DATA/results/base_rates.json and product/app/site/data/base_rates.json (aggregates only).
Wilson 95% intervals for proportions; games, not players, are the natural clusters, so intervals are a
lower bound on uncertainty and are labelled as such.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for sub in ("product", "product/stats", "product/ledger"):
    sys.path.insert(0, str(ROOT / sub))
from event_moves import SCALE  # noqa: E402

DATA = Path(os.environ.get("COURTSIDE_DATA", ROOT / "product" / "data_private"))


def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return (None, None, None)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (p, c - h, c + h)


def trajectories(events: pd.DataFrame, games: pd.DataFrame) -> pd.DataFrame:
    tip = games.set_index("game_id").tipoff_utc
    season = games.set_index("game_id").season
    e = events.copy()
    e["pkey"] = e.player_id.fillna("name:" + e.player_name_raw.fillna(""))
    e = e.sort_values("report_ts_utc")
    rows = []
    for (gid, team, pk), g in e.groupby(["game_id", "team", "pkey"], sort=False):
        statuses = [g.status_before.iloc[0]] + list(g.status_after) if not g.is_initial_listing.iloc[0] in (True, "true", "True") else list(g.status_after)
        listed = [s for s in statuses if s != "not_listed"]
        first = listed[0] if listed else "not_listed"
        final = g.status_after.iloc[-1]
        ranks = [SCALE[s] for s in statuses]
        steps = np.sign(np.diff(ranks)) if len(ranks) > 1 else np.array([])
        steps = steps[steps != 0]
        reversal = bool(len(steps) >= 2 and np.any(steps[1:] != steps[:-1]))
        n_changes = int((g.is_initial_listing.astype(str).str.lower() == "false").sum())
        last_change = g[g.is_initial_listing.astype(str).str.lower() == "false"].report_ts_utc.max()
        mins_before_tip = ((pd.Timestamp(tip[gid]) - pd.Timestamp(last_change)).total_seconds() / 60
                           if isinstance(last_change, str) else np.nan)
        rows.append({"game_id": gid, "season": season.get(gid), "team": team, "first": first, "final": final,
                     "ever_questionable": "questionable" in statuses, "n_changes": n_changes,
                     "reversal": reversal, "last_change_min_before_tip": mins_before_tip})
    return pd.DataFrame(rows)


def summarise(t: pd.DataFrame) -> dict:
    out = {}
    for season, s in t.groupby("season"):
        q = s[s["first"] == "questionable"]
        final_out = int((q["final"] == "out").sum())
        final_play = int(q["final"].isin(["available", "probable", "not_listed"]).sum())
        changed = s[s.n_changes > 0]
        late = changed.last_change_min_before_tip
        out[season] = {
            "games": int(s.game_id.nunique()), "player_game_listings": int(len(s)),
            "questionable_first": int(len(q)),
            "questionable_to_out": wilson(final_out, len(q)),
            "questionable_to_playing_status": wilson(final_play, len(q)),
            "share_with_a_change": wilson(int(len(changed)), int(len(s))),
            "reversal_rate_among_changed": wilson(int(changed.reversal.sum()), int(len(changed))),
            "median_min_before_tip_of_last_change": float(late.median()) if len(late.dropna()) else None,
            "share_last_change_within_90min": wilson(int((late <= 90).sum()), int(late.notna().sum())),
        }
    return out


def main():
    games = pd.read_csv(DATA / "reference" / "games.csv", dtype=str)
    ev_files = sorted((DATA / "official_events").glob("*.csv.gz"))
    events = pd.concat([pd.read_csv(f, dtype=str) for f in ev_files], ignore_index=True)
    t = trajectories(events, games)
    res = {"note": "Descriptive. Wilson 95% intervals treat listings as independent, so they understate uncertainty "
                   "(listings in one game share timing). 'Playing status' = available, probable or dropped from the report.",
           "by_season": summarise(t)}
    (DATA / "results").mkdir(parents=True, exist_ok=True)
    (DATA / "results" / "base_rates.json").write_text(json.dumps(res, indent=1, default=float))
    site = ROOT / "product" / "app" / "site" / "data"
    site.mkdir(parents=True, exist_ok=True)
    (site / "base_rates.json").write_text(json.dumps(res, default=float))
    print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
