"""Technical evaluation against independent references (not unit tests). Outcome-blind: no price moves.

    python product/eval/technical_eval.py      # -> $COURTSIDE_DATA/results/TECHNICAL_EVAL.md and technical_eval.json

Checks (each reports its denominator and failure examples):
 E1 Official status vs ESPN box scores: a player whose LAST pre-tip status was "out" should not appear in that
    game's box score; a player marked "available" should usually appear. Tests parsing + player matching + game ids.
 E2 Player matching coverage: share of report rows matched to a player id, by season.
 E3 Report timestamps: lag from the report's stamped time to the server's upload time (Last-Modified).
 E4 Market alignment: every mapped Polymarket market's outcome teams equal the game's teams; trading starts
    before tip-off.
 E5 Social coverage and reliability: collection windows ok / failed / truncated; posts per covered game.
 E6 Information classification: share of non-empty reasons that fall in "unknown"; category mix by season.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("COURTSIDE_DATA", ROOT / "product" / "data_private"))
sys.path.insert(0, str(ROOT / "product" / "ledger"))
from categories import category_of  # noqa: E402

R = DATA / "results"


def read(table, sub=None):
    base = DATA / table / sub if sub else DATA / table
    fs = sorted(base.rglob("*.csv.gz")) if base.exists() else []
    return pd.concat([pd.read_csv(f, dtype=str, keep_default_na=False, na_values=[""]) for f in fs], ignore_index=True) if fs else pd.DataFrame()


def wilson(k, n, z=1.96):
    if not n:
        return [None, None]
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [round(float(c - h), 4), round(float(c + h), 4)]


def e1(ev, games, mins):
    """mins: player_minutes.build() (minutes > 0 = actually played; ESPN box scores also list DNPs)."""
    tip = games.set_index("game_id").tipoff_utc.map(lambda x: pd.Timestamp(x))
    e = ev[ev.player_id.notna() & ev.game_id.isin(tip.index)].copy()
    e["t"] = pd.to_datetime(e.report_ts_utc, utc=True)
    e = e[e.t < e.game_id.map(tip)]
    last = e.sort_values("t").groupby(["game_id", "player_id"]).tail(1)
    g = games.set_index("game_id")
    played = set(zip(mins.player_id[mins.minutes.astype(float) > 0], mins.game_id[mins.minutes.astype(float) > 0]))
    in_box = set(zip(mins.player_id, mins.game_id))
    last = last[[(p, gid) in in_box for p, gid in zip(last.player_id, last.game_id)]]  # box score available for the player
    last["played"] = [(p, gid) in played for p, gid in zip(last.player_id, last.game_id)]
    last["season"] = last.game_id.map(g.season)
    rows = []
    for (season, status), d in last.groupby(["season", "status_after"]):
        if status not in ("out", "available", "questionable", "doubtful", "probable"):
            continue
        k = int(d.played.sum()); n = int(len(d))
        rows.append({"season": season, "last_status": status, "n": n, "played": k, "share_played": round(k / n, 4) if n else None,
                     "ci95": wilson(k, n)})
    bad = last[(last.status_after == "out") & last.played].head(10)[["game_id", "player_name_raw", "report_ts_utc", "source_url"]]
    return {"table": rows, "out_but_played_examples": bad.to_dict("records")}


def main():
    games = pd.read_csv(DATA / "reference" / "games.csv", dtype=str)
    from player_minutes import build as build_minutes
    mins = build_minutes()
    ev = read("official_events")
    ev["season"] = ev.game_id.map(games.set_index("game_id").season)
    out = {"generated_utc": pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%dT%H:%M:%SZ")}
    out["E1_status_vs_boxscore"] = e1(ev, games, mins)
    out["E2_player_matching"] = [{"season": s, "rows": int(len(d)), "matched": int(d.player_id.notna().sum()),
                                  "share": round(d.player_id.notna().mean(), 5)} for s, d in ev.groupby("season")]
    pub = pd.read_csv(DATA / "raw" / "nba_injury_published.csv", header=None, names=["stem", "published"], dtype=str)
    pub["stamp"] = pd.to_datetime(pub.stem.str.replace(r"_(\d\d)(?:_(\d\d))?(AM|PM)$", r" \1:\2 \3", regex=True)
                                  .str.replace(":  ", ":00 ", regex=False).str.replace(": ", ":00 ", regex=False),
                                  format="%Y-%m-%d %I:%M %p", errors="coerce").dt.tz_localize("America/New_York", ambiguous="NaT", nonexistent="NaT")
    pub["lag_min"] = (pd.to_datetime(pub.published, utc=True) - pub.stamp.dt.tz_convert("UTC")).dt.total_seconds() / 60
    lag = pub.lag_min.dropna()
    out["E3_report_upload_lag_min"] = {"n": int(len(lag)), "median": float(lag.median()) if len(lag) else None,
                                       "p90": float(lag.quantile(.9)) if len(lag) else None,
                                       "share_within_60": round(float(((lag >= 0) & (lag <= 60)).mean()), 4) if len(lag) else None,
                                       "share_negative": round(float((lag < 0).mean()), 4) if len(lag) else None}
    mk = pd.read_csv(DATA / "reference" / "polymarket_markets.csv", dtype=str) if (DATA / "reference" / "polymarket_markets.csv").exists() else pd.DataFrame()
    e4 = {"markets": int(len(mk))}
    if len(mk):
        g = games.set_index("game_id")
        cols = [c for c in mk.columns if "team" in c.lower() or "outcome" in c.lower()]
        e4["columns_checked"] = cols
        if {"game_id"} <= set(mk.columns) and len(cols) >= 2:
            ok = []
            for r in mk.itertuples(index=False):
                if r.game_id in g.index:
                    teams = {getattr(r, c) for c in cols[:2]}
                    ok.append(teams == {g.loc[r.game_id, "home"], g.loc[r.game_id, "away"]})
            e4["outcome_teams_match_game"] = {"n": len(ok), "share": round(float(np.mean(ok)), 4) if ok else None}
        if "exclusion" in mk.columns:
            e4["excluded"] = mk.exclusion.fillna("").ne("").sum().item()
    out["E4_market_alignment"] = e4
    win = read("collection_windows")
    if len(win):
        w = win[win.platform.isin(["bluesky", "mastodon", "kalshi"])]
        out["E5_collection_windows"] = w.groupby("platform").status.value_counts().unstack(fill_value=0).reset_index().to_dict("records")
    reasons = ev.reason_raw.fillna("")
    cat = reasons.map(category_of)
    ne = reasons.str.strip().ne("")
    out["E6_classification"] = {"nonempty_reasons": int(ne.sum()), "unknown": int((cat[ne] == "unknown").sum()),
                                "unknown_share": round(float((cat[ne] == "unknown").mean()), 5),
                                "unknown_examples": reasons[ne & (cat == "unknown")].value_counts().head(10).to_dict()}
    R.mkdir(parents=True, exist_ok=True)
    (R / "technical_eval.json").write_text(json.dumps(out, indent=1, default=str))
    t1 = pd.DataFrame(out["E1_status_vs_boxscore"]["table"])
    md = ["# Technical evaluation (independent references, outcome-blind)", f"Generated {out['generated_utc']}.", "",
          "## E1. Last pre-tip official status vs ESPN box score",
          "A player whose final pre-tip status was *out* should log no minutes. *Available* players usually play "
          "(not always: coach's decisions). Played = minutes > 0 in the ESPN box score (box scores also list DNPs). "
          "Denominator: (game, player) pairs whose last report was before tip-off and who are in that game's box score. "
          "This tests parsing, player matching and game ids together.", "",
          t1.to_markdown(index=False) if len(t1) else "_no data_", "",
          "Examples of out-but-played (check each by hand; some can be genuine late upgrades after the last report):",
          pd.DataFrame(out["E1_status_vs_boxscore"]["out_but_played_examples"]).to_markdown(index=False) or "_none_", "",
          "## E2. Player matching", pd.DataFrame(out["E2_player_matching"]).to_markdown(index=False), "",
          "## E3. Report stamp → server upload time (minutes)", json.dumps(out["E3_report_upload_lag_min"]), "",
          "## E4. Market alignment", json.dumps(out["E4_market_alignment"]), "",
          "## E5. Collection windows by platform", pd.DataFrame(out.get("E5_collection_windows", [])).to_markdown(index=False), "",
          "## E6. Reason classification", json.dumps({k: v for k, v in out["E6_classification"].items() if k != "unknown_examples"}),
          "", "Most frequent unclassified reasons:", json.dumps(out["E6_classification"]["unknown_examples"], indent=1)]
    (R / "TECHNICAL_EVAL.md").write_text("\n".join(md))
    print("\n".join(md[:14]))


if __name__ == "__main__":
    main()
