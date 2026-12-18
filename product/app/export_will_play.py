"""'Will he play?' page data: how often each first-listed status ends at each listed status by tip-off.

    python product/app/export_will_play.py      # after export_v1.py; writes site/data/v1/stats/will_play.json

Descriptive, official injury report only (no prices). Same definitions as product/stats/base_rates.py:
one listing = one (game, team, player); first = first listed status; final = status in the last pre-tip report;
'playing' = available, probable or dropped from the report. The final listed status is not minutes played.
"""
from __future__ import annotations

import json
import os
from collections import defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("COURTSIDE_DATA", ROOT / "product" / "data_private"))
OUT = ROOT / "product" / "app" / "site" / "data" / "v1"
FIRST = ("out", "doubtful", "questionable", "probable")
PLAY = {"available", "probable", "not_listed"}
MIN_PLAYER = 5  # player rows need at least this many listings with that first status


def outcome(final: str) -> str:
    return "out" if final == "out" else "play" if final in PLAY else "undecided"


def main():
    games = pd.read_csv(DATA / "reference" / "games.csv", dtype=str).set_index("game_id")
    ev = pd.concat([pd.read_csv(f, dtype=str) for f in sorted((DATA / "official_events").glob("*.csv.gz"))],
                   ignore_index=True)
    ev = ev[ev.game_id.isin(games.index)]
    ev["pkey"] = ev.player_id.fillna("name:" + ev.player_name_raw.fillna(""))
    ev["tip"] = ev.game_id.map(games.tipoff_utc)
    ev = ev[ev.report_ts_utc < ev.tip].sort_values("report_ts_utc")
    names = {p["player_id"]: p["name"] for p in json.loads((OUT / "players" / "index.json").read_text())}

    zero = lambda: {"n": 0, "out": 0, "play": 0, "undecided": 0}  # noqa: E731
    by_season = defaultdict(lambda: defaultdict(zero))           # season -> first -> counts
    by_team = defaultdict(lambda: defaultdict(lambda: defaultdict(zero)))  # season -> team -> first
    by_player = defaultdict(lambda: defaultdict(zero))           # pkey -> first
    pteam = {}
    for (gid, team, pk), g in ev.groupby(["game_id", "team", "pkey"], sort=False):
        listed = [s for s in g.status_after if s != "not_listed"]
        if not listed or listed[0] not in FIRST:
            continue
        first, res = listed[0], outcome(g.status_after.iloc[-1])
        season = games.season[gid]
        for c in (by_season[season][first], by_season["all"][first], by_team[season][team][first],
                  by_team["all"][team][first], by_player[pk][first]):
            c["n"] += 1
            c[res] += 1
        pteam[pk] = (g.report_ts_utc.iloc[-1], team) if pk not in pteam or g.report_ts_utc.iloc[-1] > pteam[pk][0] else pteam[pk]

    players = []
    for pk, d in by_player.items():
        keep = {f: c for f, c in d.items() if c["n"] >= MIN_PLAYER}
        if not keep:
            continue
        name = names.get(pk) or pk.removeprefix("name:")
        if "," in name and pk.startswith("name:"):
            last, first_ = name.split(",", 1)
            name = f"{first_.strip()} {last.strip()}"
        players.append({"player_id": None if pk.startswith("name:") else pk, "name": name, "team": pteam[pk][1], "by_first": keep})
    players.sort(key=lambda p: -sum(c["n"] for c in p["by_first"].values()))

    seasons = sorted(s for s in by_season if s != "all")
    out = {
        "tier": "descriptive",
        "note": "Official NBA injury report only. Outcome = the player's listed status in the last report before tip-off "
                "(available, probable or dropped from the report count as playing); it is not minutes played. "
                f"Player rows need at least {MIN_PLAYER} listings. Listings are not independent, so treat small samples with care.",
        "seasons": ["all"] + seasons,
        "by_season": {s: dict(v) for s, v in by_season.items()},
        "by_team": {s: {t: dict(f) for t, f in v.items()} for s, v in by_team.items()},
        "players": players,
    }
    (OUT / "stats").mkdir(parents=True, exist_ok=True)
    (OUT / "stats" / "will_play.json").write_text(json.dumps(out, separators=(",", ":")))
    q = out["by_season"]["all"].get("questionable", {})
    print(f"will_play.json: {len(seasons)} seasons, {len(players)} players; all-season questionable n={q.get('n')}, "
          f"out={q.get('out')}, play={q.get('play')}")


if __name__ == "__main__":
    main()
