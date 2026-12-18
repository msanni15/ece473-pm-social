"""Manual condition: the baseline-packet rows a participant may see at the replay clock.

    python product/eval/user_study/reveal_packet.py 2025-01-15 2025-01-15T23:30Z [--game <game_id>] [--since 2025-01-15T23:00Z]

Prints every row of baseline_packet_<day>.csv with public_utc <= clock (rows after --since are marked NEW),
so the facilitator reveals exactly what was public then and nothing later. Price-chart rows have no time:
cut the screenshot at the clock.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path

import pandas as pd

STUDY = Path(os.environ.get("COURTSIDE_DATA", Path(__file__).resolve().parents[2] / "data_private")) / "eval" / "user_study"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("day")
    ap.add_argument("clock", help="replay clock, UTC (e.g. 2025-01-15T23:30Z)")
    ap.add_argument("--since", help="previous clock step; rows after it are marked NEW")
    ap.add_argument("--game", help="only this game_id (each game is cut at its own tip-off)")
    a = ap.parse_args()
    p = pd.read_csv(STUDY / f"baseline_packet_{a.day}.csv")
    if a.game:
        p = p[p["game_id"] == a.game]
    t = pd.to_datetime(p["public_utc"], utc=True, errors="coerce")
    clock = pd.Timestamp(a.clock).tz_convert("UTC") if pd.Timestamp(a.clock).tzinfo else pd.Timestamp(a.clock, tz="UTC")
    since = None
    if a.since:
        s = pd.Timestamp(a.since)
        since = s.tz_convert("UTC") if s.tzinfo else s.tz_localize("UTC")
    shown = p[t <= clock].assign(_t=t[t <= clock])
    for _, r in shown.iterrows():
        new = "NEW " if since is not None and r["_t"] > since else "    "
        print(f"{new}{r['_t']:%Y-%m-%d %H:%M} UTC  {r['game_id']}  {r['source']:<26} {r['url']}")
    charts = p[t.isna()]
    print(f"\n{len(shown)} of {len(p) - len(charts)} timed rows public at {clock:%Y-%m-%d %H:%M} UTC; "
          f"{len(charts)} price chart(s): cut each screenshot at this clock.")


if __name__ == "__main__":
    main()
