"""Market data quality by season, blind to outcomes.

Measures what the price data can support (coverage, activity, liquidity, timestamp resolution, staleness,
gaps) and how many official status changes have a usable pre-game price history around them. It never
computes a price change, a direction-signed move or anything compared with news, so it can be run on the
confirmatory seasons before the spec is frozen without looking at the test.

    python product/eval/market_quality.py            -> results/market_quality.json and .csv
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
STALE = pd.Timedelta(minutes=30)   # same staleness rule as stats/event_moves.price_at


def load(table: str, season: str) -> pd.DataFrame:
    f = DATA / table / "polymarket" / f"{season}.csv.gz"
    return pd.read_csv(f, dtype=str) if f.exists() else pd.DataFrame()


def usable_event(trade_ts: np.ndarray, t_report: pd.Timestamp, tip: pd.Timestamp) -> dict:
    """Is there a non-stale price at the report and at the window edges? (No prices are compared.)"""
    start = t_report - pd.Timedelta(hours=2)
    end = min(t_report + pd.Timedelta(minutes=30), tip)

    def fresh(t):
        before = trade_ts[trade_ts <= t.value]
        return len(before) > 0 and (t.value - before.max()) <= STALE.value

    return {"price_at_start": fresh(start), "price_at_report": fresh(t_report), "price_at_end": fresh(end),
            "trades_2h_before": int(((trade_ts > start.value) & (trade_ts <= t_report.value)).sum()),
            "trades_30m_after": int(((trade_ts > t_report.value) & (trade_ts <= end.value)).sum())}


def season_quality(season: str, games: pd.DataFrame, events: pd.DataFrame) -> dict:
    g = games[(games.season == season) & (pd.to_datetime(games.tipoff_utc, utc=True) < pd.Timestamp.now(tz="UTC"))]
    tr = load("trades", season)
    # one collection window is logged per game that has a market (the reference map can lag a running job)
    win = load("collection_windows", season)
    n_market = int(len(win)) if len(win) else None
    out_status = win.status.value_counts().to_dict() if len(win) else {}
    out = {"season": season, "games_played": int(len(g)), "games_with_market": n_market,
           "collection_windows_status": out_status, "trades_file": bool(len(tr))}
    mk_path = DATA / "reference" / "polymarket_markets.csv"
    if mk_path.exists():
        mk = pd.read_csv(mk_path, dtype=str)
        mk = mk[mk.game_id.isin(g.game_id) & mk.condition_id.notna()]
        if "listing" in mk.columns and len(mk):
            out["listing"] = mk.listing.value_counts(dropna=True).to_dict()
    if tr.empty:
        out["note"] = "no trades file yet (collection in progress or no markets)"
        return out
    tr["t"] = pd.to_datetime(tr.ts_utc, utc=True).astype("datetime64[ns, UTC]")
    tr["usd"] = tr["size"].astype(float) * tr.price.astype(float)
    tips = g.set_index("game_id").tipoff_utc.map(lambda x: pd.Timestamp(x))
    tr = tr[tr.game_id.isin(tips.index)]
    tr["to_tip_h"] = (tr.game_id.map(tips) - tr.t).dt.total_seconds() / 3600
    per = tr.groupby("game_id").agg(n=("t", "size"), usd=("usd", "sum"),
                                    n_6h=("to_tip_h", lambda h: int((h <= 6).sum())),
                                    n_2h=("to_tip_h", lambda h: int((h <= 2).sum())),
                                    last_age_min=("to_tip_h", lambda h: float(h.min() * 60)),
                                    wallets=("wallet", "nunique"))
    gm = int(out["games_with_market"] or 0)
    q = lambda s, p: None if s.empty else round(float(s.quantile(p)), 2)  # noqa: E731
    # gaps between consecutive trades in the last 6 h before tip-off, per game
    gaps = []
    for gid, d in tr[tr.to_tip_h <= 6].sort_values("t").groupby("game_id"):
        gaps.append(d.t.diff().dt.total_seconds().div(60).max() if len(d) > 1 else np.nan)
    gaps = pd.Series(gaps, dtype=float).dropna()
    sec = tr.t.dt.second
    out.update({
        "games_with_any_pregame_trade": int(len(per)),
        "share_market_games_with_trade": round(len(per) / gm, 3) if gm else None,
        "trades_per_game": {"median": q(per.n, .5), "p25": q(per.n, .25), "p75": q(per.n, .75)},
        "usd_volume_per_game_48h": {"median": q(per.usd, .5), "p25": q(per.usd, .25), "p75": q(per.usd, .75)},
        "trades_last_6h": {"median": q(per.n_6h, .5)},
        "trades_last_2h": {"median": q(per.n_2h, .5)},
        "distinct_wallets_per_game": {"median": q(per.wallets, .5)},
        "minutes_from_last_trade_to_tip": {"median": q(per.last_age_min, .5), "p90": q(per.last_age_min, .9)},
        "share_games_fresh_price_at_tip": round(float((per.last_age_min <= 30).sum() / gm), 3) if gm else None,
        "max_gap_minutes_last_6h": {"median": q(gaps, .5), "p90": q(gaps, .9)},
        "timestamp_resolution": "1 s" if sec.nunique() > 50 else "coarser than 1 s (check)",
    })
    # events with a usable pre-game history (official layer x market layer; no price comparison)
    ev = events[events.game_id.isin(per.index)] if len(events) else events
    ev = ev[ev.is_initial_listing.astype(str).str.lower() == "false"] if len(ev) else ev
    if len(ev):
        ts_by_game = {gid: d.t.astype("int64").to_numpy() for gid, d in tr.groupby("game_id")}
        rows = []
        for e in ev.itertuples():
            tip = tips[e.game_id]
            t_rep = pd.Timestamp(e.report_ts_utc)
            if t_rep >= tip:
                continue
            rows.append(usable_event(ts_by_game[e.game_id], t_rep, tip))
        u = pd.DataFrame(rows)
        all_ev = events[(events.is_initial_listing.astype(str).str.lower() == "false")
                        & events.game_id.isin(g.game_id)]
        out["status_changes_in_played_games"] = int(len(all_ev))
        out["status_changes_with_any_trades"] = int(len(u))
        out["status_changes_usable"] = int((u.price_at_start & u.price_at_report & u.price_at_end).sum()) if len(u) else 0
        out["status_changes_fresh_at_report"] = int(u.price_at_report.sum()) if len(u) else 0
    else:
        out["status_changes_in_played_games"] = 0
        out["note_events"] = "no official events for this season yet (report download in progress)"
    return out


def main():
    games = pd.read_csv(DATA / "reference" / "games.csv", dtype=str)
    ef = DATA / "official_events" / "official_events.csv.gz"
    events = pd.read_csv(ef, dtype=str) if ef.exists() else pd.DataFrame()
    seasons = ["2023-24", "2024-25", "2025-26", "2026-27"]
    res = [season_quality(s, games, events) for s in seasons]
    outdir = DATA / "results"
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "market_quality.json").write_text(json.dumps(res, indent=1, default=str))
    flat = pd.json_normalize(res)
    flat.to_csv(outdir / "market_quality.csv", index=False)
    print(flat.set_index("season").T.to_string())


if __name__ == "__main__":
    sys.exit(main())
