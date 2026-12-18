"""Per-game minutes from cached ESPN box scores, and the pre-registered 'rotation player' flag.

    python product/ledger/player_minutes.py

Output: $COURTSIDE_DATA/reference/player_game_minutes.csv
    player_id, team, game_id, game_date_local, tipoff_utc, minutes (0 for a DNP listed in the box score)
rotation_flag(...) is computed from earlier games only: a player is a rotation player for a game if he
averaged >= 20 minutes over his team's previous 10 games (games he missed count as 0). No look-ahead.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from pmsocial.config import TEAMS  # noqa: E402

DATA = Path(os.environ.get("COURTSIDE_DATA", ROOT / "product" / "data_private"))
NAME_TO_KEY = {v[0]: k for k, v in TEAMS.items()} | {"LA Clippers": "lac"}


def build() -> pd.DataFrame:
    games = pd.read_csv(DATA / "reference" / "games.csv", dtype=str)
    rows = []
    for g in games.itertuples():
        f = DATA / "raw" / "espn" / "summary" / f"{g.espn_event_id}.json"
        if not f.exists():
            continue
        s = json.loads(f.read_text())
        for tb in s.get("boxscore", {}).get("players", []):
            team = NAME_TO_KEY.get(tb["team"]["displayName"])
            for st in tb.get("statistics", []):
                keys = st.get("keys") or []
                if "minutes" not in keys:
                    continue
                k = keys.index("minutes")
                for a in st.get("athletes", []):
                    v = (a.get("stats") or [None] * (k + 1))[k] if a.get("stats") else None
                    try:
                        mins = float(v)
                    except (TypeError, ValueError):
                        mins = 0.0
                    rows.append({"player_id": f"espn:{a['athlete']['id']}", "team": team, "game_id": g.game_id,
                                 "game_date_local": g.game_date_local, "tipoff_utc": g.tipoff_utc, "minutes": mins})
    return pd.DataFrame(rows).drop_duplicates(["player_id", "game_id"])


def prior_minutes(minutes: pd.DataFrame, player_id: str, team: str, tipoff_utc: str, n_games: int = 10) -> float | None:
    """Average minutes over the team's previous n_games before tipoff (missed games = 0); None if < n_games."""
    tm = minutes[minutes.team == team]
    prev = tm[tm.tipoff_utc < tipoff_utc].drop_duplicates("game_id").sort_values("tipoff_utc").tail(n_games).game_id
    if len(prev) < n_games:
        return None
    return float(tm[(tm.player_id == player_id) & tm.game_id.isin(prev)].minutes.sum() / n_games)


def rotation_flag(minutes: pd.DataFrame, player_id: str, team: str, tipoff_utc: str,
                  n_games: int = 10, threshold: float = 20.0) -> bool | None:
    """True/False from the team's previous n_games before this tipoff; None if the team has < n_games."""
    tm = minutes[minutes.team == team]
    prev = tm[tm.tipoff_utc < tipoff_utc].drop_duplicates("game_id").sort_values("tipoff_utc").tail(n_games).game_id
    if len(prev) < n_games:
        return None
    mine = tm[(tm.player_id == player_id) & tm.game_id.isin(prev)].minutes.sum()
    return bool(mine / n_games >= threshold)


if __name__ == "__main__":
    m = build()
    out = DATA / "reference" / "player_game_minutes.csv"
    m.to_csv(out, index=False)
    print(f"{len(m)} player-games -> {out}")
