"""Fetch ESPN game summaries (box scores) for given seasons into $COURTSIDE_DATA/raw/espn/summary.

    python -m product.collectors.reference.espn_summaries 2024-25 [2025-26 ...]

Uses the cached, spaced `espn_reference.get` (0.2 s between requests) and the games in reference/games.csv.
Unlike `espn_reference.py` it does not rebuild any reference table, so it is safe to run on a data folder whose
reference tables must not change. `ledger/player_minutes.py` reads these files for the rotation filter.
"""
import sys

import pandas as pd

from product.collectors.reference import espn_reference as er


def main(seasons):
    g = pd.read_csv(er.DATA / "reference" / "games.csv", dtype=str)
    for season in seasons:
        games = g[(g.season == season) & g.espn_event_id.notna()]
        fails = 0
        for r in games.itertuples():
            if er.get(f"{er.SITE}/summary", {"event": r.espn_event_id},
                      er.RAW / "summary" / f"{r.espn_event_id}.json") is None:
                fails += 1
        print(season, len(games), "games, failed", fails, flush=True)


if __name__ == "__main__":
    main(sys.argv[1:] or ["2024-25"])
