"""Data quality and sufficiency report: coverage by season, source and information category.

Blind to outcomes: counts, coverage, timing and price-data quality only. No price move is computed.
Run after collection (it reads whatever exists and says what is missing):

    python product/eval/market_quality.py && python product/eval/data_report.py
    -> $COURTSIDE_DATA/results/DATA_QUALITY_REPORT.md (+ data_report.json)
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product" / "ledger"))
from categories import CATEGORIES, category_of  # noqa: E402

DATA = Path(os.environ.get("COURTSIDE_DATA", ROOT / "product" / "data_private"))
SEASONS = ["2019-20", "2020-21", "2021-22", "2022-23", "2023-24", "2024-25", "2025-26", "2026-27"]
ROLE = {"2024-25": "development", "2025-26": "confirmatory", "2026-27": "confirmatory"}
# Official totals (NBA): regular-season games and playoff games, used to check the schedule build
OFFICIAL = {"2019-20": (1059, 83), "2020-21": (1080, 85), "2021-22": (1230, 87), "2022-23": (1230, 84),
            "2023-24": (1230, 82), "2024-25": (1230, 84), "2025-26": (1230, 85)}
PLAN_SIGMA, Z = 2.5, 1.6449 + 0.8416   # planning SD (points) from spec section 6; one-sided 5%, 80% power


def n_needed(delta_pts: float, sigma: float = PLAN_SIGMA) -> int:
    return int(round((Z * sigma / delta_pts) ** 2))


def read_csv(path: Path, **kw) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str, **kw) if path.exists() and path.stat().st_size > 1 else pd.DataFrame()


def season_of_report(name: str) -> str | None:
    d = pd.Timestamp(name[:10])
    y = d.year if d.month >= 9 else d.year - 1
    if d < pd.Timestamp("2020-12-01") and d >= pd.Timestamp("2019-09-01"):
        return "2019-20"
    return f"{y}-{str(y + 1)[2:]}"


def main():
    games = read_csv(DATA / "reference" / "games.csv")
    players = read_csv(DATA / "reference" / "players.csv")
    events = read_csv(DATA / "official_events" / "official_events.csv.gz")
    attempts = read_csv(DATA / "collection_windows" / "nba_pdf" / "attempts.csv")
    mq_path = DATA / "results" / "market_quality.json"
    mq = {r["season"]: r for r in json.loads(mq_path.read_text())} if mq_path.exists() else {}
    ctx = {n: read_csv(DATA / "context" / f"{n}.csv") for n in ("sportsbook_lines", "officials", "starters")}
    pdfs = sorted(p.stem for p in (DATA / "raw" / "nba_injury_pdf").glob("*.pdf"))
    out, md = {}, []

    # ---- 1. schedule / reference
    rows = []
    for s in SEASONS:
        g = games[games.season == s]
        reg, po = int((g.phase == "regular").sum()), int((g.phase == "playoffs").sum())
        exp = OFFICIAL.get(s)
        rows.append({"season": s, "role": ROLE.get(s, "official layer only"), "games": len(g), "regular": reg,
                     "playoffs": po, "playin": int((g.phase == "playin").sum()),
                     "check": ("in progress" if exp is None else
                               "matches official" if (reg, po) == exp else f"MISMATCH (official {exp[0]}/{exp[1]})")})
    sched = pd.DataFrame(rows)
    out["schedule"] = rows

    # ---- 2. official reports: downloaded / parsed / events by category
    by_season_pdf = pd.Series([season_of_report(p) for p in pdfs]).value_counts() if pdfs else pd.Series(dtype=int)
    att = attempts.assign(season=attempts["query"].str[4:].map(season_of_report)) if len(attempts) else attempts
    rep_rows = []
    for s in SEASONS:
        a = att[att.season == s] if len(att) else att
        rep_rows.append({"season": s, "reports_on_disk": int(by_season_pdf.get(s, 0)),
                         "attempts_logged": int(len(a)), "found": int((a.status == "ok").sum()) if len(a) else 0,
                         "failed": int((a.status == "failed").sum()) if len(a) else 0})
    reports = pd.DataFrame(rep_rows)
    out["official_reports"] = rep_rows

    cat_tab = pd.DataFrame()
    if len(events):
        events = events.assign(season=events.game_id.map(games.set_index("game_id").season),
                               category=events.reason_raw.map(category_of),
                               kind=events.is_initial_listing.str.lower().map({"true": "listing", "false": "change"}))
        cat_tab = events.pivot_table(index="category", columns=["season", "kind"], values="event_id",
                                     aggfunc="count", fill_value=0)
        unmatched = events.player_id.isna().groupby(events.season).mean().round(4).to_dict()
        unknown_cat = events[(events.category == "unknown") & ~events.reason_raw.fillna("-").isin(["-", ""])]
        out["events"] = {"by_season_kind": events.groupby(["season", "kind"]).size().unstack(fill_value=0).to_dict(),
                         "unmatched_player_share": unmatched,
                         "uncategorised_nonempty_reasons": int(len(unknown_cat)),
                         "uncategorised_examples": unknown_cat.reason_raw.head(10).tolist()}

    # ---- 3. markets
    mrows = []
    for s in SEASONS:
        r = mq.get(s)
        if not r:
            mrows.append({"season": s, "status": "no market data (Polymarket game markets begin 2023-24 playoffs/dailies)"
                          if s < "2023-24" else "not measured yet"})
            continue
        mrows.append({"season": s, "games_with_market": r.get("games_with_market"),
                      "games_with_pregame_trade": r.get("games_with_any_pregame_trade"),
                      "median_trades_48h": (r.get("trades_per_game") or {}).get("median"),
                      "median_trades_last_2h": (r.get("trades_last_2h") or {}).get("median"),
                      "median_usd_48h": (r.get("usd_volume_per_game_48h") or {}).get("median"),
                      "fresh_price_at_tip": r.get("share_games_fresh_price_at_tip"),
                      "status_changes": r.get("status_changes_in_played_games"),
                      "usable_status_changes": r.get("status_changes_usable"),
                      "status": r.get("note") or r.get("note_events") or "measured"})
    markets = pd.DataFrame(mrows)
    out["markets"] = mrows

    # ---- 4. context sources
    played = games[pd.to_datetime(games.tipoff_utc, utc=True) < pd.Timestamp.now(tz="UTC")]
    gs = played.set_index("game_id").season   # shares are of games already played
    crow = []
    for s in SEASONS:
        n = int((played.season == s).sum())
        line = ctx["sportsbook_lines"]
        lg = line[line.game_id.map(gs) == s] if len(line) else line
        crow.append({"season": s, "games": n,
                     "sportsbook_close": round(len(lg) / n, 3) if n else None,
                     "sportsbook_open": round(lg.ml_home_open.notna().sum() / n, 3) if n and len(lg) else 0.0,
                     "provider": "|".join(sorted(lg.provider.dropna().unique())) if len(lg) else "",
                     "officials": round(ctx["officials"].game_id.map(gs).eq(s).groupby(ctx["officials"].game_id).any().sum() / n, 3)
                     if n and len(ctx["officials"]) else None,
                     "starters": round(ctx["starters"][ctx["starters"].game_id.map(gs) == s].game_id.nunique() / n, 3)
                     if n and len(ctx["starters"]) else None})
    context = pd.DataFrame(crow)
    out["context"] = crow

    # ---- 5. social
    soc_dir = DATA / "social_posts"
    out["social"] = sorted(str(p.relative_to(DATA)) for p in soc_dir.rglob("*.csv*")) if soc_dir.exists() else []
    # per season x platform: imported months, games with tip-off search windows, distinct posts, status claims
    srow = []
    for plat_dir in sorted(soc_dir.glob("*")) if soc_dir.exists() else []:
        for season_dir in sorted(plat_dir.glob("*")):
            files = sorted(season_dir.glob("*.csv*"))
            posts = pd.concat([pd.read_csv(f, dtype=str, keep_default_na=False, usecols=["post_id", "availability_claim", "relevance_pass"])
                               for f in files], ignore_index=True).drop_duplicates("post_id")
            wfiles = [DATA / "collection_windows" / plat_dir.name / season_dir.name / f.name for f in files]
            win = pd.concat([pd.read_csv(f, dtype=str, keep_default_na=False) for f in wfiles if f.exists()], ignore_index=True) \
                if any(f.exists() for f in wfiles) else pd.DataFrame(columns=["run_id", "status"])
            tip_runs = win[~win.run_id.str.contains("-preview-", regex=False)] if len(win) else win
            srow.append({"season": season_dir.name, "platform": plat_dir.name, "months": len(files),
                         "months_list": ", ".join(f.name[:7] for f in files),
                         "games_covered": int(tip_runs.run_id.nunique()) if len(tip_runs) else 0,
                         "posts": int(len(posts)), "relevant_posts": int((posts.relevance_pass == "True").sum()),
                         "claim_posts": int((posts.availability_claim != "none").sum()),
                         "failed_windows": int((win.status == "failed").sum()) if len(win) else 0,
                         "truncated_windows": int((win.status == "truncated").sum()) if len(win) else 0})
    out["social_coverage"] = srow

    # ---- 6. sufficiency
    suff = [{"min_detectable_pts": d, "n_eff_needed": n_needed(d)} for d in (0.5, 1.0, 2.0)]
    out["sufficiency"] = {"planning_sigma_pts": PLAN_SIGMA, "needed": suff,
                          "note": "sigma is the spec's planning guess; replaced by the 2024-25 estimate before freezing"}

    # ---- markdown
    t = lambda df: df.to_markdown(index=False) if len(df) else "_none_"  # noqa: E731
    md += ["# Courtside data quality and sufficiency report",
           f"Generated {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC. Outcome-blind: counts, coverage and data quality "
           "only. No price moves were computed.\n",
           "## 1. Schedule (ESPN), checked against official NBA totals", t(sched),
           f"\nPlayers: {players.player_id.nunique() if len(players) else 0} players, {len(players)} roster spells.\n",
           "## 2. Official injury reports", t(reports)]
    if "events" in out:
        md += ["\n### Events by information category (rows: category; columns: season, change/listing)",
               cat_tab.to_markdown() if len(cat_tab) else "_none_",
               f"\nUnmatched player share by season: {out['events']['unmatched_player_share']}. "
               f"Uncategorised non-empty reasons: {out['events']['uncategorised_nonempty_reasons']}."]
    md += ["\n## 3. Markets (Polymarket, 48 h before tip-off)", t(markets),
           "\n## 4. Other pre-game information (ESPN summaries; share of games played)", t(context),
           "\nTiming: officials are posted at 9 a.m. ET by league practice (not observed); starters are a post-game label "
           "(announcement time unknown); sportsbook lines have open/close only, no timestamps. ESPN's news and "
           "injury blocks are current-only and excluded.",
           "\n## 5. Monitored social platforms (Misimi's collectors; Reddit via Arctic Shift search API, spec §4a)", t(pd.DataFrame(srow)),
           "\n## 6. Sufficiency (planning)", t(pd.DataFrame(suff)),
           f"\nn_eff needed = ((z_0.95 + z_0.80) × σ / δ)², σ = {PLAN_SIGMA} points (planning guess). Usable "
           "status changes per season are in section 3; n_eff after clustering is smaller than n."]
    res = DATA / "results"
    res.mkdir(parents=True, exist_ok=True)
    (res / "DATA_QUALITY_REPORT.md").write_text("\n".join(md) + "\n")
    (res / "data_report.json").write_text(json.dumps(out, indent=1, default=str))
    print("\n".join(md))


if __name__ == "__main__":
    sys.exit(main())
