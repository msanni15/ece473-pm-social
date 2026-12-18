"""Export derived, non-sensitive JSON for the static Courtside app (product/app/site/data/).

    python product/app/export.py

Safeguards
  * FREEZE LOCK: price-move fields (pre, post, social_to_official, wallet flow) for the confirmatory seasons
    (2025-26, 2026-27) are exported only if product/spec/FROZEN.txt exists. Before the freeze those events
    are shown without outcomes, so building the app can never be a way to look at the test.
  * PRIVACY: no wallet addresses, author IDs or full post text leave private data. Wallet flow is aggregated
    into size buckets; posts are a link, platform, time, claim and an excerpt of at most 280 characters.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for sub in ("product", "product/ledger", "product/stats", "product/collectors/official", "product/collectors/reference", "src"):
    sys.path.insert(0, str(ROOT / sub))
import contract  # noqa: E402
from event_moves import SCALE, _trades_of, direction, moves, team_prices  # noqa: E402

MOVES = None

DATA = Path(os.environ.get("COURTSIDE_DATA", ROOT / "product" / "data_private"))
SITE = ROOT / "product" / "app" / "site"
CONFIRMATORY = {"2025-26", "2026-27"}
FROZEN = (ROOT / "product" / "spec" / "FROZEN.txt").exists()
BUCKETS = [(0, 100, "<$100"), (100, 1_000, "$100-1k"), (1_000, 10_000, "$1k-10k"), (10_000, np.inf, ">$10k")]


def read_all(table: str, sub: str | None = None) -> pd.DataFrame:
    base = DATA / table / sub if sub else DATA / table
    files = sorted(base.rglob("*.csv.gz")) + sorted(base.rglob("*.csv")) if base.exists() else []
    frames = [pd.read_csv(f, dtype=str, keep_default_na=False, na_values=[""]) for f in files]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=list(contract.SCHEMAS[table]))


def season_of(game_id: str, games: pd.DataFrame) -> str:
    return games.set_index("game_id").season.get(game_id, "")


def wallet_flow(trades: pd.DataFrame, game_id: str, team: str, lo: pd.Timestamp, hi: pd.Timestamp) -> dict:
    """Net USD bought of `team` minus sold, by trade-size bucket, in (lo, hi]. No addresses."""
    t = _trades_of(trades, game_id)
    if t.empty:
        return {}
    ts = pd.to_datetime(t.ts_utc, utc=True)
    t = t[(ts > lo) & (ts <= hi)]
    if t.empty:
        return {}
    usd = t["size"].astype(float) * t.price.astype(float)
    # buying team's token or selling the other token both bet on `team`
    sign = np.where((t.outcome_team == team) == (t.side == "BUY"), 1.0, -1.0)
    out = {}
    for a, b, label in BUCKETS:
        m = (usd >= a) & (usd < b)
        out[label] = round(float((usd[m] * sign[m]).sum()), 2)
    return out


def locked_season(season: str) -> bool:
    """FREEZE LOCK: confirmatory seasons show no price outcomes until the spec is frozen."""
    return season in CONFIRMATORY and not FROZEN


def compute_moves(events, games, prices, social, trades) -> pd.DataFrame:
    """Event price moves with the analysis definitions, for unlocked seasons only. Index: event_id."""
    season = events.game_id.map(games.set_index("game_id").season)
    open_ev = events[(events.is_initial_listing.astype(str).str.lower() == "false") & ~season.map(locked_season)]
    if not (len(open_ev) and len(prices)):
        return pd.DataFrame(columns=["pre", "post", "lp_loss_usd"])
    from run_analysis import prev_report_times
    try:
        prev = prev_report_times(open_ev)
    except Exception:
        prev = pd.Series(dtype=object)
    open_ev = open_ev.assign(tipoff_utc=open_ev.game_id.map(games.set_index("game_id").tipoff_utc))
    return moves(open_ev, prices, social if len(social) else None, prev, trades=trades).set_index("event_id")


def main():
    games = pd.read_csv(DATA / "reference" / "games.csv", dtype=str)
    players = pd.read_csv(DATA / "reference" / "players.csv", dtype=str)
    names = players.drop_duplicates("player_id").set_index("player_id").name
    events = read_all("official_events")
    prices = read_all("market_prices")
    trades = read_all("trades")
    social = read_all("social_posts")
    SITE.joinpath("data", "games").mkdir(parents=True, exist_ok=True)

    # ---- price moves: exactly the analysis definitions (stats/event_moves.moves), never for locked seasons
    global MOVES
    MOVES = compute_moves(events, games, prices, social, trades)

    # ---- events
    ev_out = []
    events = events.sort_values("report_ts_utc")
    prev_by_team = {}
    for e in events.itertuples():
        key = (e.game_id, e.team)
        season = season_of(e.game_id, games)
        locked = season in CONFIRMATORY and not FROZEN
        rec = {"event_id": e.event_id, "game_id": e.game_id, "season": season, "team": e.team,
               "player_id": e.player_id, "player": names.get(e.player_id, e.player_name_raw),
               "before": e.status_before, "after": e.status_after, "reason": e.reason_raw,
               "t_off": e.report_ts_utc, "initial": str(e.is_initial_listing).lower() == "true",
               "source_url": e.source_url, "locked": locked}
        s = direction(e.status_before, e.status_after)
        rec["s"] = s
        # social: earliest relevant claim for this player before or up to 30 min after the report
        if len(social) and isinstance(e.player_id, str):
            c = social[(social.claim_player_id == e.player_id) & (social.relevance_pass.str.lower() == "true")]
            t = pd.to_datetime(c.observable_utc, utc=True)
            toff = pd.Timestamp(e.report_ts_utc)
            win = c[(t > toff - pd.Timedelta(hours=24)) & (t <= toff + pd.Timedelta(minutes=30))]
            win = win[win.availability_claim.map(lambda x: SCALE.get(x, -9)).pipe(
                lambda v: (v <= 2) if s < 0 else (v >= 3))] if s != 0 else win.iloc[0:0]
            if len(win):
                first = win.loc[pd.to_datetime(win.observable_utc).idxmin()]
                rec.update(t_soc=first.observable_utc, soc_platform=first.platform, soc_url=first.url,
                           n_posts=int(win.post_id.nunique()), n_clusters=int(win.cluster_id.nunique()),
                           lead_min=round((toff - pd.Timestamp(first.observable_utc)).total_seconds() / 60, 1))
        if not rec["initial"] and s != 0 and not locked and e.event_id in MOVES.index:
            mv = MOVES.loc[e.event_id]
            rec.update(pre=mv.pre, post=mv.post, lp_loss_usd=mv.lp_loss_usd)
            toff = pd.Timestamp(e.report_ts_utc)
            rec["flow_before_report"] = wallet_flow(trades, e.game_id, e.team, toff - pd.Timedelta(hours=2), toff)
        prev_by_team[key] = e.report_ts_utc
        ev_out.append({k: (None if isinstance(v, float) and np.isnan(v) else v) for k, v in rec.items()})

    # ---- games (board) and per-game price series (downsampled to 5 minutes)
    g_out = []
    for g in games.itertuples():
        ge = [x for x in ev_out if x["game_id"] == g.game_id]
        rec = {"game_id": g.game_id, "season": g.season, "date": g.game_date_local, "tipoff": g.tipoff_utc,
               "away": g.away, "home": g.home, "phase": g.phase,
               "n_changes": sum(1 for x in ge if not x["initial"]), "n_listed": sum(1 for x in ge if x["initial"]),
               "n_social_first": sum(1 for x in ge if x.get("lead_min") and x["lead_min"] >= 10)}
        px = team_prices(prices, g.game_id, g.home)
        if len(px):
            s5 = px.set_index("ts").p_team.resample("5min").last().dropna()
            rec["p_home_last"] = round(float(s5.iloc[-1]), 3)
            if g.season in CONFIRMATORY and not FROZEN:
                g_out.append(rec)
                continue  # freeze lock: no price paths for confirmatory games until the test is frozen
            json.dump({"game_id": g.game_id, "home": g.home,
                       "series": [[t.strftime("%Y-%m-%dT%H:%MZ"), round(float(v), 4)] for t, v in s5.items()]},
                      open(SITE / "data" / "games" / f"{g.game_id}.json", "w"))
        g_out.append(rec)

    # ---- posts (excerpts only)
    p_out = []
    if len(social):
        keep = social[social.relevance_pass.str.lower() == "true"]
        for r in keep.itertuples():
            p_out.append({"platform": r.platform, "url": r.url, "t": r.observable_utc, "game_id": r.game_id,
                          "team": r.team, "claim": r.availability_claim, "player_id": r.claim_player_id,
                          "excerpt": (r.text_excerpt or "")[:280], "duplicate": str(r.near_duplicate).lower() == "true",
                          "cluster": r.cluster_id})

    meta = {"generated_utc": pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
            "contract_version": contract.CONTRACT_VERSION, "frozen": FROZEN,
            "confirmatory_seasons": sorted(CONFIRMATORY),
            "counts": {"games": len(g_out), "events": len(ev_out), "changes": sum(1 for x in ev_out if not x["initial"]),
                       "posts": len(p_out), "price_points": int(len(prices)), "trades": int(len(trades))}}
    for name, obj in (("meta", meta), ("games", g_out), ("events", ev_out), ("posts", p_out)):
        json.dump(obj, open(SITE / "data" / f"{name}.json", "w"), default=str)
    print(json.dumps(meta, indent=1))


if __name__ == "__main__":
    main()
