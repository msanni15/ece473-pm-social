"""Live order-book snapshots for upcoming games: best bid, best ask, midpoint (public CLOB /book, no login).

    python product/collectors/market/polymarket_book.py [--hours 36]

Run every 15 minutes on game days (locally via cron, or the daily workflow). Each run appends one row per
upcoming game to $COURTSIDE_DATA/market_prices/polymarket/live_book.csv.gz (contract table market_prices,
source=midpoint, price = P(home wins) = mid of the home token's book). Historical spreads do not exist for
finished markets, so spreads are only known from the day this collector starts; that limit is documented.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "product"))
sys.path.insert(0, str(ROOT / "product" / "collectors" / "market"))
import contract  # noqa: E402
from polymarket_collect import market_for, utc, write  # noqa: E402

DATA = Path(os.environ.get("COURTSIDE_DATA", ROOT / "product" / "data_private"))
CLOB = "https://clob.polymarket.com"


def snapshot(token: str) -> dict | None:
    r = requests.get(f"{CLOB}/book", params={"token_id": token}, timeout=20,
                     headers={"User-Agent": "courtside-research/0.1"})
    if r.status_code != 200:
        return None
    j = r.json()
    bids = [float(b["price"]) for b in j.get("bids", [])]
    asks = [float(a["price"]) for a in j.get("asks", [])]
    if not bids or not asks:
        return None
    bid, ask = max(bids), min(asks)
    return {"bid": bid, "ask": ask, "mid": (bid + ask) / 2,
            "ts": pd.Timestamp(int(j["timestamp"]), unit="ms", tz="UTC") if j.get("timestamp") else pd.Timestamp.now(tz="UTC")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=float, default=36)
    a = ap.parse_args()
    games = pd.read_csv(DATA / "reference" / "games.csv", dtype=str)
    now = pd.Timestamp.now(tz="UTC")
    tip = pd.to_datetime(games.tipoff_utc, utc=True)
    up = games[(tip > now) & (tip <= now + pd.Timedelta(hours=a.hours))]
    rows, run_id, wins = [], "book-" + now.strftime("%Y%m%dT%H%M%SZ"), []
    for g in up.itertuples():
        # market metadata for future games is not cached permanently (the event may still change)
        m = market_for(g)
        if not m or m.get("exclusion"):
            continue
        snap = snapshot(m["token_home"])
        time.sleep(0.3)
        wins.append({"run_id": run_id, "platform": "polymarket", "query": f"book:{m['token_home']}",
                     "window_start_utc": utc(now), "window_end_utc": utc(now + pd.Timedelta(seconds=1)),
                     "status": "ok" if snap else "failed", "n_items": 1 if snap else None})
        if snap:
            rows.append({"venue": "polymarket", "game_id": g.game_id, "market_id": m["condition_id"],
                         "outcome_team": g.home, "ts_utc": utc(snap["ts"]), "price": round(snap["mid"], 4),
                         "bid": snap["bid"], "ask": snap["ask"], "volume": None, "source": "midpoint"})
    write(pd.DataFrame(rows), "market_prices", DATA / "market_prices" / "polymarket" / "live_book.csv.gz")
    write(pd.DataFrame(wins), "collection_windows", DATA / "collection_windows" / "polymarket" / "live_book.csv.gz")
    print(f"{len(up)} upcoming games, {len(rows)} book snapshots")


if __name__ == "__main__":
    main()
