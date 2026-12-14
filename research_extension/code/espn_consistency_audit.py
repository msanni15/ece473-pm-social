"""ESPN play-by-play consistency audit for every collected game (data quality only).

Checks per game:
  header_vs_pbp_final   ESPN's header final score equals the play-by-play final score
                        (last play in ESPN's own sequence order)
  winner_vs_polymarket  ESPN header winner equals the Polymarket resolution (outcome_prices)
  last_by_time_is_last_in_sequence  the latest wall-clock play is the final play in sequence
  backwards_wallclock   plays whose wall-clock time is >60 s later than the NEXT play's,
                        in ESPN sequence order (mis-timestamped plays)
  late_minutes          minutes between the last scoring-progress play and final_play_utc
Writes research_extension/results/phase1/dataset/espn_consistency_audit.csv
"""
import json

import numpy as np
import pandas as pd

import rx_common as rx

EXP = rx.EXT / "data/processed/expanded"
RAW = rx.EXT / "data/raw/expanded/espn"
OUT = rx.EXT / "results/phase1/dataset"

elig = pd.read_csv(EXP / "games_eligibility.csv")
cand = pd.read_csv(EXP / "candidate_games.csv").set_index("slug")
rows = []
for g in elig[elig.collected].itertuples():
    pl = pd.read_parquet(EXP / "per_game" / g.slug / "plays.parquet")  # ESPN sequence order
    ev = str(pl.espn_event_id.iloc[0])
    hdr = json.loads((RAW / f"summary_{ev}.json").read_text())["header"]["competitions"][0]["competitors"]
    h = {c["homeAway"]: (int(c["score"]), bool(c.get("winner"))) for c in hdr}
    last_seq = pl.iloc[-1]
    ts = pl.ts
    by_time = pl.dropna(subset=["ts"]).sort_values("ts", kind="stable")
    nxt = ts.shift(-1)
    backwards = int(((ts - nxt).dt.total_seconds() > 60).sum())
    prog = pl.dropna(subset=["ts"]).copy()
    prog["tot"] = prog.score_home + prog.score_away
    last_progress = prog[prog.tot == prog.tot.max()].ts.min()
    prices = json.loads(cand.loc[g.slug, "outcome_prices"]) if isinstance(cand.loc[g.slug, "outcome_prices"], str) else None
    pm_home_win = None
    if prices:
        # candidate_table outcome order follows the market's outcomes list (away label first for these markets)
        outs = [cand.loc[g.slug, "outcome_away"], cand.loc[g.slug, "outcome_home"]]
        pm_home_win = float(prices[1]) > .5
    rows.append({"slug": g.slug, "split": g.split, "espn_event_id": ev,
                 "header_home": h["home"][0], "header_away": h["away"][0],
                 "pbp_final_home": int(last_seq.score_home), "pbp_final_away": int(last_seq.score_away),
                 "header_vs_pbp_final_ok": (h["home"][0], h["away"][0]) == (int(last_seq.score_home), int(last_seq.score_away)),
                 "espn_home_win": h["home"][1], "polymarket_home_win": pm_home_win,
                 "winner_vs_polymarket_ok": (pm_home_win is None) or (pm_home_win == h["home"][1]),
                 "last_by_time_is_last_in_sequence": bool(by_time.index[-1] == pl.dropna(subset=["ts"]).index[-1]),
                 "backwards_wallclock_plays": backwards,
                 "minutes_after_last_score_change": float((pd.Timestamp(g.final_play_utc) - last_progress).total_seconds() / 60),
                 "eligible_social": g.eligible_social})
a = pd.DataFrame(rows)
a["espn_flag"] = (~a.header_vs_pbp_final_ok) | (~a.winner_vs_polymarket_ok) | (~a.last_by_time_is_last_in_sequence) \
    | (a.minutes_after_last_score_change > 10)
a.to_csv(OUT / "espn_consistency_audit.csv", index=False)
print(a.groupby("split")[["header_vs_pbp_final_ok", "winner_vs_polymarket_ok", "last_by_time_is_last_in_sequence"]].mean().round(3))
print("flagged:", int(a.espn_flag.sum()), "| eligible & flagged by split:", a[a.espn_flag & a.eligible_social].split.value_counts().to_dict())
print(a[a.espn_flag][["slug", "split", "header_home", "header_away", "pbp_final_home", "pbp_final_away",
                      "winner_vs_polymarket_ok", "last_by_time_is_last_in_sequence", "backwards_wallclock_plays",
                      "minutes_after_last_score_change"]].to_string(index=False))
print("backwards wallclock plays: games with >0:", int((a.backwards_wallclock_plays > 0).sum()))
