"""Exploratory (development season only): trading costs and bid-ask bounce around official reports.

    python product/stats/spread.py [--season 2024-25]

Why: event moves use the last trade price in 1-cent ticks. If takers simply trade more on one side after the news
(sell after a downgrade), the last trade lands on the bid and the "price" falls by up to half a spread although the
quote midpoint did not move. This script measures how large that can be. It never reads a confirmatory season and
uses no social data.

Measures, all on the team-win-probability scale (the other token's trades are mapped to 1 - p with the side flipped):
  signed_spread   per game, median over 5-min buckets in the 2 h before tip-off with both buyer- and
                  seller-initiated trades: VWAP(buys) - VWAP(sells). An effective-spread estimate that uses the
                  taker side, so unlike Roll it is defined whenever both sides trade.
  balanced_post   s * [m(T_off + 30 min) - m(T_off - 5 min)], where m(t) = midpoint of the last buyer-initiated and
                  the last seller-initiated trade at or before t (each at most 30 min old). Bounce-robust.
  news_side_share share of taker trades in (T_off, T_off + 30 min] on the side the news favours.
Outputs: $COURTSIDE_DATA/results/development/spread_economics.json (aggregates only).
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("COURTSIDE_DATA", ROOT / "product" / "data_private"))
LOCKED = {"2025-26", "2026-27"}
STALE = pd.Timedelta(minutes=30)


def team_scale(trades: pd.DataFrame, team: str) -> pd.DataFrame:
    """Trades on either token as (ts, p, sign) for P(team wins); sign +1 = taker bought the team."""
    t = trades.copy()
    own = t.outcome_team.eq(team)
    sign = np.where(t.side.str.upper().eq("BUY"), 1, -1)
    t["p"] = np.where(own, t.price.astype(float), 1 - t.price.astype(float))
    t["sign"] = np.where(own, sign, -sign)
    t["ts"] = pd.to_datetime(t.ts_utc, utc=True)
    t["w"] = t["size"].astype(float).clip(lower=0)
    return t.sort_values("ts")[["ts", "p", "sign", "w"]]


def signed_spread(t: pd.DataFrame, lo: pd.Timestamp, hi: pd.Timestamp, bucket: str = "5min") -> float:
    w = t[(t.ts > lo) & (t.ts <= hi) & (t.w > 0)]
    if w.empty:
        return np.nan
    vals = []
    for _, b in w.groupby(w.ts.dt.floor(bucket)):
        buy, sell = b[b.sign > 0], b[b.sign < 0]
        if len(buy) and len(sell):
            vals.append(np.average(buy.p, weights=buy.w) - np.average(sell.p, weights=sell.w))
    return float(np.median(vals)) if vals else np.nan


def balanced_price(t: pd.DataFrame, at: pd.Timestamp) -> float:
    """Midpoint of the last buyer- and seller-initiated trade at or before `at`, each at most 30 min old."""
    past = t[(t.ts <= at) & (t.ts > at - STALE)]
    buy, sell = past[past.sign > 0], past[past.sign < 0]
    if buy.empty or sell.empty:
        return np.nan
    return float((buy.p.iloc[-1] + sell.p.iloc[-1]) / 2)


def news_side_share(t: pd.DataFrame, s: int, lo: pd.Timestamp, hi: pd.Timestamp) -> float:
    w = t[(t.ts > lo) & (t.ts <= hi)]
    if w.empty or w.w.sum() == 0:
        return np.nan
    return float(w.w[w.sign == s].sum() / w.w.sum())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", default="2024-25")
    a = ap.parse_args()
    if a.season in LOCKED:
        raise SystemExit("Refusing: confirmatory season (exploratory spread analysis is development-only).")
    m = pd.read_csv(DATA / "results" / "development" / "event_moves.csv")
    ev = pd.read_csv(DATA / "official_events" / "official_events.csv.gz", dtype=str, usecols=["event_id", "team"])
    ev = ev[ev.event_id.isin(m.event_id)]
    trades = pd.read_csv(DATA / "trades" / "polymarket" / f"{a.season}.csv.gz", dtype=str)
    games = pd.read_csv(DATA / "reference" / "games.csv", dtype=str).set_index("game_id")
    team_of = {}
    if ev is not None and "event_id" in ev:
        team_of = dict(zip(ev.event_id, ev.team))
    by_game = dict(tuple(trades.groupby("game_id")))
    rows, spreads = [], {}
    for r in m.itertuples():
        team = team_of.get(r.event_id)
        tg = by_game.get(r.game_id)
        if team is None or tg is None or pd.isna(r.post):
            continue
        t = team_scale(tg, team)
        t_off = pd.Timestamp(r.t_off)
        if r.game_id not in spreads:
            tip = pd.Timestamp(games.loc[r.game_id, "tipoff_utc"]) if r.game_id in games.index else t_off
            spreads[r.game_id] = signed_spread(t, tip - pd.Timedelta(hours=2), tip)
        b0, b1 = balanced_price(t, t_off - pd.Timedelta(minutes=5)), balanced_price(t, t_off + pd.Timedelta(minutes=30))
        rows.append({"event_id": r.event_id, "game_id": r.game_id, "s": r.s, "post": r.post,
                     "balanced_post": r.s * (b1 - b0) if not (np.isnan(b0) or np.isnan(b1)) else np.nan,
                     "spread": spreads[r.game_id], "roll": r.roll_spread,
                     "news_side_share": news_side_share(t, int(r.s), t_off, t_off + pd.Timedelta(minutes=30))})
    d = pd.DataFrame(rows)
    both = d.dropna(subset=["post", "balanced_post"])
    sp = d.drop_duplicates("game_id").spread.dropna()
    pts = lambda x: None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x) * 100, 3)
    out = {"label": "Exploratory (development, 2024-25)", "events": int(len(d)),
           "games_with_signed_spread": int(sp.size), "signed_spread_median_pts": pts(sp.median()),
           "signed_spread_iqr_pts": [pts(sp.quantile(.25)), pts(sp.quantile(.75))],
           "roll_spread_median_pts": pts(d.drop_duplicates("game_id").roll.median()),
           "post_last_trade_mean_pts": pts(d.post.mean()),
           "events_with_balanced_price": int(len(both)),
           "post_last_trade_mean_pts_same_events": pts(both.post.mean()),
           "post_balanced_mean_pts": pts(both.balanced_post.mean()),
           "events_with_signed_spread": int(d.spread.notna().sum()),
           "share_abs_post_exceeds_half_spread": float((d.post.abs() > d.spread / 2)[d.spread.notna()].mean()),
           "share_abs_post_exceeds_full_spread": float((d.post.abs() > d.spread)[d.spread.notna()].mean()),
           "share_post_zero": float((d.post.abs() < 1e-9).mean()),
           "taker_after_report_mean_pts": pts((d.post - d.spread / 2)[d.spread.notna()].mean()),
           "news_side_share_mean": float(d.news_side_share.mean()),
           "taker_after_report_note": ("signed post move minus half the game's signed spread: what a taker who acts on the "
                                       "official report at T_off - 5 min and marks at T_off + 30 min keeps before fees; an upper "
                                       "bound, since someone who only sees the report trades after T_off."),
           "note": ("If post_balanced_mean is much smaller than post_last_trade_mean, part of the last-trade move is "
                    "bid-ask bounce from one-sided order flow, not a change in the price level.")}
    out_dir = DATA / "results" / "development"
    (out_dir / "spread_economics.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
