"""Build the contract's `games` and `players` reference tables from ESPN (public, no login).

    python product/collectors/reference/espn_reference.py --seasons 2024-25 2025-26 2026-27

Sources
  * games:   site.api scoreboard per local date (Oct 1 - Jun 30 of each season).
  * players: roster spells from each game's box score (players listed for a team in a game, including
             DNPs), plus the season roster from sports.core.api for players who never appeared in a box
             score (long-term injuries), who get the whole season as their spell.

Leakage notes (found Dec 17, 2026):
  * the `injuries` block of ESPN's game *summary* is the CURRENT injury list, not the list as of that game,
    so it is never used;
  * sports.core.api .../seasons/{year}/teams/{id}/athletes returns the CURRENT roster for every year (2025
    and 2026 gave identical lists), so season rosters are used only for the season in progress. Past
    seasons rely on box scores; players absent from every box score are matched by name later.

Every HTTP response is cached under $COURTSIDE_DATA/raw/espn/, so reruns are resumable and offline.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import unicodedata
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "product"))
from pmsocial.config import TEAMS  # noqa: E402

import contract  # noqa: E402

SITE = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba"
CORE = "https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba"
DATA = Path(os.environ.get("COURTSIDE_DATA", ROOT / "product" / "data_private"))
RAW = DATA / "raw" / "espn"
OUT = DATA / "reference"
NAME_TO_KEY = {v[0]: k for k, v in TEAMS.items()} | {"LA Clippers": "lac"}
SESSION = requests.Session()
SESSION.headers["User-Agent"] = "courtside-research/0.1"
_last = [0.0]


def get(url: str, params: dict | None, cache: Path, min_interval: float = 0.2, refresh: bool = False):
    """GET JSON with a file cache. Returns None (never an empty dict) when the request fails.
    refresh=True refetches even if cached (for days whose games may not have finished)."""
    if cache.exists() and not refresh:
        return json.loads(cache.read_text())
    for attempt in range(4):
        wait = min_interval - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        try:
            r = SESSION.get(url, params=params, timeout=30)
        except requests.RequestException:
            time.sleep(2 ** attempt)
            continue
        if r.status_code == 200:
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(r.text)
            return r.json()
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(2 ** attempt * 2)
            continue
        return None
    return None


def normalize(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9 ]", "", s.replace("-", " "))
    return re.sub(r"\s+", " ", s).strip()


# COVID-era seasons ran outside October-June: the 2019-20 restart (bubble) ended Oct 11, 2020 and
# 2020-21 ran Dec 22, 2020 - Jul 20, 2021.
SEASON_SPAN = {"2019-20": ("2019-10-01", "2020-10-15"), "2020-21": ("2020-12-01", "2021-07-25")}


def season_dates(season: str) -> pd.DatetimeIndex:
    y = int(season[:4])
    lo, hi = SEASON_SPAN.get(season, (f"{y}-10-01", f"{y + 1}-06-30"))
    return pd.date_range(lo, hi, freq="D")


SKIP_STATUS = {"STATUS_POSTPONED", "STATUS_CANCELED"}
# Scheduled games up to two days ahead are included: next-day injury reports already list them and the
# Tonight board / market collector look 36 h ahead. Their box scores are fetched only once completed.
LOOKAHEAD = pd.Timedelta(days=2)


def scoreboard_stale(sb: dict) -> bool:
    """A cached scoreboard must be refetched if any game on it had not finished (and was not
    postponed or cancelled) when it was saved."""
    return any(e.get("status", {}).get("type", {}).get("state") != "post"
               and e.get("status", {}).get("type", {}).get("name") not in SKIP_STATUS
               for e in sb.get("events", []))


def phase_of(ev: dict) -> str | None:
    t = ev.get("season", {}).get("type")
    notes = " ".join(n.get("headline", "") for n in ev["competitions"][0].get("notes", []))
    if t == 2:
        return "cup_final" if (re.search(r"Cup|In-Season Tournament", notes) and re.search(r"Championship|Final", notes)) else "regular"
    if t == 5:
        return "playin"
    if t == 3:
        return "playoffs"
    return None  # preseason, all-star


def build_games(season: str, today: pd.Timestamp) -> tuple[pd.DataFrame, list[dict]]:
    rows, fails = [], []
    for d in season_dates(season):
        if d > today + LOOKAHEAD:
            break
        ds = d.strftime("%Y%m%d")
        cache = RAW / "scoreboard" / f"{ds}.json"
        # a cached scoreboard is stale if any game on it had not finished when it was saved
        stale = cache.exists() and scoreboard_stale(json.loads(cache.read_text()))
        sb = get(f"{SITE}/scoreboard", {"dates": ds}, cache, refresh=stale)
        if sb is None:
            fails.append({"date": ds, "what": "scoreboard"})
            continue
        for ev in sb.get("events", []):
            if ev.get("status", {}).get("type", {}).get("name") in SKIP_STATUS:
                continue  # listed on the original date but never played there (made up later under a new date)
            ph = phase_of(ev)
            side = {c["homeAway"]: NAME_TO_KEY.get(c["team"]["displayName"]) for c in ev["competitions"][0]["competitors"]}
            if ph is None or None in side.values() or len(side) != 2:
                continue
            day = d.strftime("%Y-%m-%d")
            rows.append({"game_id": f"nba-{side['away']}-{side['home']}-{day}", "season": season,
                         "game_date_local": day, "away": side["away"], "home": side["home"],
                         "tipoff_utc": pd.Timestamp(ev["date"]).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
                         "phase": ph, "espn_event_id": ev["id"], "polymarket_condition_id": None,
                         "kalshi_event_ticker": None,
                         "_completed": ev.get("status", {}).get("type", {}).get("completed", False)})
    g = pd.DataFrame(rows).drop_duplicates("game_id")
    return g, fails


def boxscore_appearances(games: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
    rows, fails = [], []
    for g in games[games._completed].itertuples():
        s = get(f"{SITE}/summary", {"event": g.espn_event_id}, RAW / "summary" / f"{g.espn_event_id}.json")
        if s is None:
            fails.append({"game_id": g.game_id, "what": "summary"})
            continue
        for team_block in s.get("boxscore", {}).get("players", []):
            key = NAME_TO_KEY.get(team_block["team"]["displayName"])
            if key not in (g.away, g.home):
                continue
            for stat in team_block.get("statistics", []):
                for a in stat.get("athletes", []):
                    rows.append({"player_id": f"espn:{a['athlete']['id']}", "name": a["athlete"]["displayName"],
                                 "team": key, "date": g.game_date_local, "season": g.season})
    return pd.DataFrame(rows).drop_duplicates(), fails


def season_rosters(season: str) -> tuple[pd.DataFrame, list[dict]]:
    """Players on each team's season roster (core API), including those with no box-score appearance."""
    y = int(season[:4]) + 1  # ESPN labels 2024-25 as 2025
    rows, fails = [], []
    teams = get(f"{CORE}/seasons/{y}/teams", {"limit": 50}, RAW / "core" / f"teams_{y}.json")
    if teams is None:
        return pd.DataFrame(), [{"season": season, "what": "core teams"}]
    for ref in teams.get("items", []):
        tid = re.search(r"/teams/(\d+)", ref["$ref"]).group(1)
        t = get(f"{CORE}/seasons/{y}/teams/{tid}", None, RAW / "core" / f"team_{y}_{tid}.json")
        key = NAME_TO_KEY.get(t.get("displayName", "")) if t else None
        if key is None:
            continue
        ath = get(f"{CORE}/seasons/{y}/teams/{tid}/athletes", {"limit": 100}, RAW / "core" / f"athletes_{y}_{tid}.json")
        if ath is None:
            fails.append({"season": season, "team": key, "what": "core roster"})
            continue
        for aref in ath.get("items", []):
            aid = re.search(r"/athletes/(\d+)", aref["$ref"]).group(1)
            a = get(f"{CORE}/seasons/{y}/athletes/{aid}", None, RAW / "core" / "athlete" / f"{y}_{aid}.json")
            if a is None:
                fails.append({"season": season, "athlete": aid, "what": "core athlete"})
                continue
            rows.append({"player_id": f"espn:{aid}", "name": a.get("displayName") or a.get("fullName"),
                         "team": key, "season": season})
    return pd.DataFrame(rows), fails


def spells(app: pd.DataFrame, roster: pd.DataFrame, games: pd.DataFrame, today: pd.Timestamp) -> pd.DataFrame:
    """One row per contiguous stretch of a player on a team. A spell is broken when the player appears for
    another team in between. Players only on a season roster get that season's first..last game dates."""
    out = []
    if len(app):
        app = app.sort_values(["player_id", "date"])
        for pid, g in app.groupby("player_id"):
            block = (g.team != g.team.shift()).cumsum()
            for _, s in g.groupby(block):
                out.append({"player_id": pid, "name": s.name.iloc[-1], "team": s.team.iloc[0],
                            "valid_from": s.date.min(), "valid_to": s.date.max(), "season": s.season.iloc[-1]})
    sp = pd.DataFrame(out)
    seen = set(zip(sp.player_id, sp.season)) if len(sp) else set()
    for r in roster.itertuples() if len(roster) else []:
        if (r.player_id, r.season) in seen:
            continue
        gs = games[games.season == r.season]
        out.append({"player_id": r.player_id, "name": r.name, "team": r.team, "valid_from": gs.game_date_local.min(),
                    "valid_to": gs.game_date_local.max(), "season": r.season})
    sp = pd.DataFrame(out)
    # a spell still running in the current season is open-ended
    last_day = games.game_date_local.max()
    cur = games.season.max()
    sp.loc[(sp.season == cur) & (sp.valid_to >= (pd.Timestamp(last_day) - pd.Timedelta(days=21)).strftime("%Y-%m-%d")),
           "valid_to"] = None
    sp["name_normalized"] = sp.name.map(normalize)
    sp["aliases"] = None
    return sp


def replace_seasons(stored_path: Path, fresh: pd.DataFrame, seasons: list[str]) -> pd.DataFrame:
    """Stored rows for seasons not rebuilt in this run, plus the fresh rows for the rebuilt ones."""
    if stored_path.exists() and stored_path.stat().st_size > 1:
        old = pd.read_csv(stored_path, dtype=str)
        if "season" in old.columns:
            old = old[~old.season.isin(seasons)]
            return pd.concat([old, fresh.astype(str).where(fresh.notna(), None)], ignore_index=True)
    return fresh


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seasons", nargs="+", default=["2024-25", "2025-26", "2026-27"])
    ap.add_argument("--today", default=pd.Timestamp.now(tz="America/New_York").strftime("%Y-%m-%d"))
    args = ap.parse_args()
    today = pd.Timestamp(args.today)
    OUT.mkdir(parents=True, exist_ok=True)
    all_games, all_app, all_roster, fails = [], [], [], []
    for season in args.seasons:
        g, f = build_games(season, today); fails += f
        a, f = boxscore_appearances(g); fails += f
        current = g.game_date_local.max() >= (today - pd.Timedelta(days=30)).strftime("%Y-%m-%d") if len(g) else False
        r, f = season_rosters(season) if current else (pd.DataFrame(), [])
        fails += f
        print(f"{season}: {len(g)} games, {len(a)} box-score appearances, {len(r)} season-roster rows, "
              f"{len(fails)} failures so far", flush=True)
        all_games.append(g); all_app.append(a); all_roster.append(r)
    games = pd.concat(all_games, ignore_index=True)
    # Spells are always recomputed from every season's stored box-score appearances, so a
    # partial rebuild (the daily job rebuilds only the current season) gives the same spells
    # as a full one. (Merging spell rows instead cut spells that crossed the rebuilt range.)
    app = replace_seasons(OUT / "appearances.csv.gz", pd.concat(all_app, ignore_index=True), args.seasons)
    roster = replace_seasons(OUT / "season_rosters.csv", pd.concat(all_roster, ignore_index=True), args.seasons)
    games = replace_seasons(OUT / "games.csv", games.drop(columns="_completed"), args.seasons)
    games = games.sort_values("tipoff_utc").reset_index(drop=True)
    sp = spells(app, roster, games, today)
    players = sp[list(contract.SCHEMAS["players"])].drop_duplicates(["player_id", "team", "valid_from"])
    app.to_csv(OUT / "appearances.csv.gz", index=False)
    roster.to_csv(OUT / "season_rosters.csv", index=False)
    for df, table in ((games, "games"), (players, "players")):
        errs = contract.validate(df.astype(object).where(df.notna(), None), table)
        if errs:
            raise SystemExit(f"{table} failed the contract:\n" + "\n".join(errs))
        df.to_csv(OUT / f"{table}.csv", index=False)
    pd.DataFrame(fails).to_csv(OUT / "reference_failures.csv", index=False)
    print(f"wrote {len(games)} games, {len(players)} player spells, {len(fails)} failures -> {OUT}")


if __name__ == "__main__":
    main()
