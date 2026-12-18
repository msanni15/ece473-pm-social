"""Polymarket NBA moneyline markets: identifiers, 1-minute prices and wallet-level trades (public, no login).

    python product/collectors/market/polymarket_collect.py --seasons 2025-26 2024-25 2026-27 [--max-games N]

For every game in $COURTSIDE_DATA/reference/games.csv:
  1. Gamma /events?slug=<game_id> -> the moneyline market (outcome tokens matched to teams by label, never by
     position, using the repo's frozen rule in src/pmsocial/polymarket.candidate_table; a game-winner market that
     Polymarket mis-tagged as 'totals' is accepted only under mislabelled_moneyline's narrow rule).
  2. Prices: Polymarket retired CLOB /prices-history (HTTP 410, checked Dec 17, 2026) and its replacement
     (data-api /v2/prices-history) returns only 12-hour points for resolved markets. Minute prices are
     therefore derived from trades: last trade per minute, as P(home wins); an away-token trade at p counts
     as 1 - p (complementary outcome tokens of one condition). Minutes with no trade have no row.
  3. Data /v2/trades for the condition, paged back (newest first) to tipoff - 48h. Kept fields: wallet
     (proxy_wallet), side, token, size, price, timestamp, transaction hash. Profile fields (name, pseudonym,
     bio, image) are dropped before anything is written.
Outputs per season (contract tables): market_prices/polymarket/<season>.csv.gz, trades/polymarket/<season>.csv.gz,
collection_windows/polymarket/<season>.csv.gz, and reference/polymarket_markets.csv (game -> condition id).
Raw responses are cached under $COURTSIDE_DATA/raw/polymarket/ (resumable). Requests are single-threaded and
spaced; repeated 403/429 responses stop the run instead of retrying harder.
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import re
import sys
import time
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "product"))
from pmsocial.config import TEAMS  # noqa: E402
from pmsocial.polymarket import candidate_table  # noqa: E402

import contract  # noqa: E402

GAMMA, CLOB, DATA_API = "https://gamma-api.polymarket.com", "https://clob.polymarket.com", "https://data-api.polymarket.com"
DATA = Path(os.environ.get("COURTSIDE_DATA", ROOT / "product" / "data_private"))
RAW = DATA / "raw" / "polymarket"
PRE = pd.Timedelta(hours=48)
KEEP = ["proxy_wallet", "side", "token_id", "condition_id", "size", "price", "timestamp", "outcome",
        "outcome_index", "transaction_hash"]
S = requests.Session()
S.headers["User-Agent"] = "courtside-research/0.1"
_state = {"last": 0.0, "blocked": 0}


class Blocked(RuntimeError):
    pass


def get(url, params, interval=0.25):
    for attempt in range(5):
        wait = interval - (time.time() - _state["last"])
        if wait > 0:
            time.sleep(wait)
        _state["last"] = time.time()
        try:
            r = S.get(url, params=params, timeout=30)
        except requests.RequestException:
            time.sleep(2 ** attempt)
            continue
        if r.status_code == 200:
            _state["blocked"] = 0
            return r.json()
        if r.status_code in (403, 429):
            _state["blocked"] += 1
            if _state["blocked"] >= 5:
                raise Blocked(f"{r.status_code} from {url}: stopping instead of retrying harder")
            time.sleep(30 * (attempt + 1))
            continue
        if r.status_code >= 500:
            time.sleep(2 ** attempt * 2)
            continue
        return None
    return None


def cached(name: str, fn, final: bool = True):
    """File cache. final=False (data still changing, e.g. a game not yet played) skips writing."""
    p = RAW / name
    if p.exists():
        return json.loads(gzip.decompress(p.read_bytes()))
    obj = fn()
    if obj is not None and final:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(gzip.compress(json.dumps(obj).encode()))
    return obj


def utc(ts) -> str:
    return pd.Timestamp(ts).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


NICK_TO_KEY = {v[1].lower(): k for k, v in TEAMS.items()}
DAILIES_UNTIL = "2024-10-01"  # before the 2024-25 season Polymarket bundled game markets into one event per day


def dailies_match(markets: list[dict], home: str, away: str) -> dict | None:
    """The market in a 'nba-dailies-<date>' bundle whose two outcomes are exactly these teams.
    Tokens are matched to teams by outcome label, never by position."""
    for m in markets:
        try:
            outcomes, tokens = json.loads(m["outcomes"]), json.loads(m["clobTokenIds"])
        except (KeyError, TypeError, ValueError):
            continue
        keys = [NICK_TO_KEY.get(o.strip().lower()) for o in outcomes]
        if len(keys) == 2 and set(keys) == {home, away} and len(tokens) == 2:
            tok = dict(zip(keys, tokens))
            return {"condition_id": m["conditionId"], "token_home": tok[home], "token_away": tok[away],
                    "volume": m.get("volume"), "exclusion": None, "listing": "dailies"}
    return None


_VS = re.compile(r"^[A-Za-z0-9 .'&-]+ vs\.? [A-Za-z0-9 .'&-]+$")


def mislabelled_moneyline(markets: list[dict], home: str, away: str) -> dict | None:
    """Polymarket tagged some 2024-25 game-winner markets (all of them Thunder games) as sportsMarketType
    'totals', so the frozen selector finds no moneyline. Accept exactly one market whose question is plain
    '<Team> vs. <Team>' (no spread, total or period wording) and whose two outcomes are exactly these teams;
    tokens are matched by outcome label. Anything else stays an exclusion."""
    plain = [m for m in markets if _VS.match((m.get("question") or "").strip())]
    hit = dailies_match(plain, home, away) if len(plain) == 1 else None
    if hit:
        hit["listing"] = "game_mislabelled_type"
    return hit


def market_for(game) -> dict | None:
    evs = cached(f"gamma/{game.game_id}.json", lambda: get(f"{GAMMA}/events", {"slug": game.game_id}))
    if evs:
        try:
            row = candidate_table(evs).iloc[0].to_dict()
        except (KeyError, IndexError, ValueError) as e:
            # e.g. the postponed nba-mia-chi-2026-01-08 market has no gameStartTime; one bad listing must
            # not stop a season. Recorded as an exclusion, never silently dropped.
            return {"exclusion": f"malformed market ({type(e).__name__}: {e})"}
        if row.get("exclusion") == "no unique moneyline market" and not any(
                m.get("sportsMarketType") == "moneyline" for m in evs[0].get("markets", [])):
            alt = mislabelled_moneyline(evs[0].get("markets", []), game.home, game.away)
            if alt:
                return alt
        row["listing"] = "game"
        return row
    if game.game_date_local < DAILIES_UNTIL:
        d = game.game_date_local
        daily = cached(f"gamma/dailies-{d}.json", lambda: get(f"{GAMMA}/events", {"slug": f"nba-dailies-{d}"}))
        if daily:
            return dailies_match(daily[0].get("markets", []), game.home, game.away)
    return None


def trades(cid: str, start: pd.Timestamp, final: bool = True) -> dict | None:
    def fetch():
        out, cursor, more = [], None, False
        while True:
            params = {"condition_id": cid, "limit": 500}
            if cursor:
                params["cursor"] = cursor
            res = get(f"{DATA_API}/v2/trades", params)
            if res is None:
                return None
            page = [{k: t.get(k) for k in KEEP} for t in res.get("data", [])]
            out.extend(page)
            more = res.get("pagination", {}).get("has_more", False)
            if not page or not more or min(t["timestamp"] for t in page) < start.timestamp():
                break
            cursor = res["pagination"]["next_cursor"]
        return {"complete_back_to_start": (not more) or bool(out and min(t["timestamp"] for t in out) < start.timestamp()),
                "trades": out}
    return cached(f"trades_v2/{cid}.json", fetch, final)


def collect(games: pd.DataFrame, run_id: str):
    mk, px, tr, win = [], [], [], []
    for i, g in enumerate(games.itertuples(), 1):
        tip = pd.Timestamp(g.tipoff_utc)
        start = tip - PRE
        m = market_for(g)
        if m is None or m.get("exclusion"):
            mk.append({"game_id": g.game_id, "condition_id": None, "exclusion": (m or {}).get("exclusion") or "no event"})
            continue
        mk.append({"game_id": g.game_id, "condition_id": m["condition_id"], "token_home": m["token_home"],
                   "token_away": m["token_away"], "volume": m["volume"], "exclusion": None,
                   "listing": m.get("listing")})
        t = trades(m["condition_id"], start, final=pd.Timestamp.now(tz="UTC") > tip + pd.Timedelta(hours=2))
        ok = t is not None
        kept = [x for x in (t or {}).get("trades", []) if start.timestamp() <= x["timestamp"] <= tip.timestamp()]
        win.append({"run_id": run_id, "platform": "polymarket", "query": f"v2/trades:{m['condition_id']}",
                    "window_start_utc": utc(start), "window_end_utc": utc(tip),
                    "status": "failed" if not ok else ("ok" if t["complete_back_to_start"] else "truncated"),
                    "n_items": len(kept) if ok else None})
        tok2team = {m["token_home"]: g.home, m["token_away"]: g.away}
        for x in kept:
            team = tok2team.get(x["token_id"])
            if team is None:
                continue
            tr.append({"venue": "polymarket", "game_id": g.game_id, "market_id": m["condition_id"],
                       "token_id": x["token_id"], "outcome_team": team,
                       "ts_utc": utc(pd.Timestamp(x["timestamp"], unit="s", tz="UTC")), "side": x["side"],
                       "price": x["price"], "size": x["size"], "wallet": x["proxy_wallet"],
                       "tx_hash": x["transaction_hash"]})
        gt = [r for r in tr if r["game_id"] == g.game_id]
        if gt:
            d = pd.DataFrame(gt)
            d["p_home"] = d.price.astype(float).where(d.outcome_team == g.home, 1 - d.price.astype(float))
            d["minute"] = pd.to_datetime(d.ts_utc).dt.floor("min")
            d = d.sort_values("ts_utc")
            agg = d.groupby("minute").agg(price=("p_home", "last"), volume=("size", lambda v: v.astype(float).sum()))
            for minute, r in agg.iterrows():
                px.append({"venue": "polymarket", "game_id": g.game_id, "market_id": m["condition_id"],
                           "outcome_team": g.home, "ts_utc": utc(minute + pd.Timedelta(minutes=1)), "price": r.price,
                           "bid": None, "ask": None, "volume": r.volume, "source": "trade_minute_end"})
        if i % 25 == 0:
            print(f"  {i}/{len(games)} games, {len(px)} prices, {len(tr)} trades", flush=True)
    return pd.DataFrame(mk), pd.DataFrame(px), pd.DataFrame(tr), pd.DataFrame(win)


def write(df: pd.DataFrame, table: str, path: Path):
    if df.empty:
        return
    df = df[list(contract.SCHEMAS[table])].astype(str).where(df.notna(), None)
    if path.exists():  # merge: partial runs (e.g. the live job's --max-games) must not drop earlier games
        old = pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""])
        old = old.astype(object).where(old.notna(), None)
        df = pd.concat([old, df], ignore_index=True)
    df = df.drop_duplicates(contract.KEYS[table], keep="last")
    errs = contract.validate(df, table)
    if errs:
        raise SystemExit(f"{table} failed the contract:\n" + "\n".join(errs))
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, compression="gzip")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seasons", nargs="+", default=["2025-26", "2024-25", "2026-27"])
    ap.add_argument("--max-games", type=int, default=None)
    a = ap.parse_args()
    games = pd.read_csv(DATA / "reference" / "games.csv", dtype=str)
    now = pd.Timestamp.now(tz="UTC")
    run_id = "pm-" + now.strftime("%Y%m%dT%H%M%SZ")
    allmk = []
    for season in a.seasons:
        horizon = now + pd.Timedelta(hours=36)  # include games about to start (live board)
        g = games[(games.season == season) & (pd.to_datetime(games.tipoff_utc) < horizon)].sort_values("tipoff_utc", ascending=False)
        if a.max_games:
            g = g.head(a.max_games)
        print(f"{season}: {len(g)} games", flush=True)
        try:
            mk, px, tr, win = collect(g, run_id)
        except Blocked as e:
            print(f"STOPPED: {e}. Rerun later; cached work is kept.", flush=True)
            raise SystemExit(2)
        allmk.append(mk)
        write(px, "market_prices", DATA / "market_prices" / "polymarket" / f"{season}.csv.gz")
        write(tr, "trades", DATA / "trades" / "polymarket" / f"{season}.csv.gz")
        write(win, "collection_windows", DATA / "collection_windows" / "polymarket" / f"{season}.csv.gz")
        print(f"{season}: {mk.condition_id.notna().sum()}/{len(mk)} games with a market, {len(px)} prices, "
              f"{len(tr)} pre-game trades, {(win.status != 'ok').sum() if len(win) else 0} non-ok windows", flush=True)
    write_markets(pd.concat(allmk), DATA / "reference" / "polymarket_markets.csv")


def write_markets(mk: pd.DataFrame, path: Path):
    """game -> market map. Merged by game_id: a run over some seasons must not erase the others."""
    if path.exists() and path.stat().st_size > 1:
        mk = pd.concat([pd.read_csv(path, dtype=str), mk.astype(str).where(mk.notna(), None)], ignore_index=True)
    mk.drop_duplicates("game_id", keep="last").sort_values("game_id").to_csv(path, index=False)


if __name__ == "__main__":
    main()
