"""Pre-game context beyond injuries, from ESPN game summaries already cached by espn_reference.py
(no new requests). Writes $COURTSIDE_DATA/context/*.csv:

  sportsbook_lines.csv  game_id, provider, home/away moneyline (close; open where given), spread, total.
                        2019-20..2022-23: ESPN "consensus" line, no open value, no timestamp (treated as
                        a closing line; unverified). 2023-24 and 2024-25: none in ESPN's data.
                        2025-26 onward: DraftKings open and close.
  officials.csv         game_id, referee names. The NBA posts crews at 9 a.m. ET on game day (league
                        practice); the posting time is a rule, not observed here.
  starters.csv          game_id, team, player_id. From the box score after the game: who started, not when
                        it was announced. Usable as a label, never as a timed event.
  schedule_context.csv  game_id, team, rest days, back-to-back, games in last 7 days. Known in advance.

Deliberately NOT extracted: the summary "news" and "injuries" blocks. Both are ESPN's feed at fetch time,
not as of the game (checked: 0 of 6 news items within 3 days of any pre-2026-27 game).

    python product/collectors/context/espn_context.py
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "product" / "collectors" / "reference"))
from espn_reference import NAME_TO_KEY  # noqa: E402  (ESPN display name -> team key)
DATA = Path(os.environ.get("COURTSIDE_DATA", ROOT / "product" / "data_private"))
SUMMARY = DATA / "raw" / "espn" / "summary"
OUT = DATA / "context"


def american_to_prob(odds) -> float | None:
    """Implied probability of American odds (with the bookmaker margin still in)."""
    try:
        o = float(str(odds).replace("+", ""))
    except (TypeError, ValueError):
        return None
    if o == 0:
        return None
    return 100 / (o + 100) if o > 0 else -o / (-o + 100)


def no_vig_home(home_odds, away_odds) -> float | None:
    """Home win probability with the margin removed proportionally."""
    h, a = american_to_prob(home_odds), american_to_prob(away_odds)
    if h is None or a is None or h + a <= 0:
        return None
    return h / (h + a)


def lines_row(game_id: str, pc: list[dict]) -> dict | None:
    if not pc:
        return None
    p = pc[0]
    ml = p.get("moneyline") or {}
    side = lambda s, k: ((ml.get(s) or {}).get(k) or {}).get("odds")  # noqa: E731
    h_close = (p.get("homeTeamOdds") or {}).get("moneyLine")
    a_close = (p.get("awayTeamOdds") or {}).get("moneyLine")
    h_close = side("home", "close") or h_close
    a_close = side("away", "close") or a_close
    h_open, a_open = side("home", "open"), side("away", "open")
    return {"game_id": game_id, "provider": (p.get("provider") or {}).get("name"),
            "ml_home_close": h_close, "ml_away_close": a_close, "ml_home_open": h_open, "ml_away_open": a_open,
            "p_home_close_novig": no_vig_home(h_close, a_close), "p_home_open_novig": no_vig_home(h_open, a_open),
            "spread_home": p.get("spread"), "total": p.get("overUnder")}


def schedule_context(games: pd.DataFrame) -> pd.DataFrame:
    g = games[games.phase.isin(["regular", "playin", "playoffs", "cup_final"])]
    long = pd.concat([g.assign(team=g.home, home_game=True), g.assign(team=g.away, home_game=False)])
    long = long.assign(date=pd.to_datetime(long.game_date_local)).sort_values(["team", "date"])
    long["prev"] = long.groupby(["team", "season"]).date.shift()
    long["rest_days"] = (long.date - long.prev).dt.days - 1
    long["back_to_back"] = long.rest_days == 0
    long["games_last_7d"] = long.groupby(["team", "season"], group_keys=False).apply(
        lambda d: d.rolling("7D", on="date", closed="left").date.count()).fillna(0).astype(int)
    return long[["game_id", "team", "home_game", "rest_days", "back_to_back", "games_last_7d"]]


def main():
    games = pd.read_csv(DATA / "reference" / "games.csv", dtype=str)
    lines, refs, starters, missing, unmapped = [], [], [], 0, 0
    for r in games.itertuples():
        f = SUMMARY / f"{r.espn_event_id}.json"
        if not f.exists():
            missing += 1
            continue
        j = json.loads(f.read_text())
        row = lines_row(r.game_id, j.get("pickcenter") or [])
        if row:
            lines.append(row)
        for o in (j.get("gameInfo") or {}).get("officials", []):
            refs.append({"game_id": r.game_id, "name": o.get("displayName"), "order": o.get("order")})
        for t in (j.get("boxscore") or {}).get("players", []):
            team = NAME_TO_KEY.get((t.get("team") or {}).get("displayName"))
            if team not in (r.home, r.away):
                unmapped += 1
                continue
            for s in t.get("statistics", []):
                for a in s.get("athletes", []):
                    if a.get("starter"):
                        starters.append({"game_id": r.game_id, "team": team, "player_id": f"espn:{a['athlete']['id']}"})
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(lines).to_csv(OUT / "sportsbook_lines.csv", index=False)
    pd.DataFrame(refs).to_csv(OUT / "officials.csv", index=False)
    pd.DataFrame(starters).to_csv(OUT / "starters.csv", index=False)
    schedule_context(games).to_csv(OUT / "schedule_context.csv", index=False)
    print(f"lines {len(lines)}, officials {len(refs)}, starters {len(starters)}, games without summary {missing}, unmapped box-score teams {unmapped} -> {OUT}")


if __name__ == "__main__":
    main()
