"""Collect the expanded 2026-27 NBA dataset (Phase 1).

For every candidate game in the frozen universe (config/phase1_config.json):
  * ESPN play-by-play (existing collector, cached)
  * Polymarket v2 trades (existing collector, cached) -> trade-only minute prices
  * Polymarket data-api v2 prices-history, 300 s buckets (REFERENCE ONLY)
  * Bluesky standardized queries (Q_full / Q_nick / Q_alias), full raw payloads
Incremental: per-game outputs and raw caches are reused on rerun. Nothing in the
original project directories is modified; existing caches are copied, not moved.

    research_extension/.venv/bin/python research_extension/code/collect_expanded.py [--workers 4] [--limit N]
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import shutil
import sys
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
EXT = ROOT / "research_extension"
sys.path.insert(0, str(ROOT / "src"))
from pmsocial import apilog, espn, polymarket  # noqa: E402
from pmsocial.bluesky import _collect_window  # noqa: E402
from pmsocial.config import DATA_API, GAMMA_API, TEAMS  # noqa: E402
from pmsocial.ingame import logit  # noqa: E402

CONFIG = EXT / "config/phase1_config.json"
RAW = EXT / "data/raw/expanded"
OUT = EXT / "data/processed/expanded"
PER_GAME = OUT / "per_game"
MIN = pd.Timedelta(minutes=1)


# ----------------------------------------------------------------------------- setup
def seed_caches():
    """Copy (never move) existing trade/ESPN caches so finished downloads are reused."""
    for sub, sources in {"polymarket": [ROOT / "data/raw/polymarket", ROOT / "data/raw/final_social/polymarket",
                                        EXT / "data/raw/fresh_holdout/polymarket"],
                         "espn": [ROOT / "data/raw/espn", ROOT / "data/raw/final_social/espn",
                                  EXT / "data/raw/fresh_holdout/espn"]}.items():
        dst = RAW / sub
        dst.mkdir(parents=True, exist_ok=True)
        for src in sources:
            if not src.exists():
                continue
            for f in src.iterdir():
                ok = f.name.startswith("trades_v2_") if sub == "polymarket" else f.suffix == ".json"
                if ok and not (dst / f.name).exists():
                    shutil.copy2(f, dst / f.name)


def discover(lo, hi):
    path = RAW / "gamma_events.json.gz"
    if path.exists():
        return json.loads(gzip.decompress(path.read_bytes()))
    result = []
    for offset in range(0, 30000, 100):
        page = apilog.get(f"{GAMMA_API}/events", {"tag_slug": "nba", "closed": "true", "limit": 100,
                                                "offset": offset, "order": "endDate", "ascending": "false"},
                          source="expanded_gamma", min_interval=.3, count_fn=len)
        if page is None:
            raise RuntimeError("Market discovery request failed")
        for event in page:
            m = polymarket.SLUG_RE.match(event.get("slug", ""))
            if m and lo <= m.group(3) <= hi:
                result.append(event)
        if not page or len(page) < 100 or min((e.get("endDate") or "9999") for e in page)[:10] < lo:
            break
    path.write_bytes(gzip.compress(json.dumps(result).encode(), mtime=0))
    return result


# ----------------------------------------------------------------------------- queries
def team_queries(abbr, cfg):
    full, nick, _ = TEAMS[abbr]
    q = {"Q_full": f'"{full}"', "Q_nick": "Blazers" if nick == "Trail Blazers" else nick}
    alias = cfg["bluesky_queries"]["aliases"].get(abbr)
    if alias:
        q["Q_alias"] = alias
    return q


def window(game):
    tip = pd.Timestamp(game.game_start_utc)
    return tip - pd.Timedelta(hours=2), tip + pd.Timedelta(hours=3, minutes=30)


def collect_bluesky(game, cfg):
    start, end = window(game)
    rawdir = RAW / "bluesky"
    rawdir.mkdir(parents=True, exist_ok=True)
    records = []
    for side in ("home", "away"):
        team = game[side]
        for qtype, query in team_queries(team, cfg).items():
            for since in pd.date_range(start, end, freq="h", inclusive="left"):
                until = min(since + pd.Timedelta(hours=1), end)
                key = {"version": "std1", "slug": game.slug, "side": side, "team": team, "qtype": qtype,
                       "query": query, "since": since.isoformat(), "until": until.isoformat()}
                digest = hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()[:24]
                path = rawdir / f"{game.slug}_{side}_{qtype}_{digest}.json"
                cached = json.loads(path.read_text()) if path.exists() else None
                if cached is None or cached.get("status") == "failed":
                    posts, status = _collect_window(query, since, until)
                    cached = {**key, "status": status, "retrieved_at": pd.Timestamp.now(tz="UTC").isoformat(),
                              "posts": posts}
                    path.write_text(json.dumps(cached))
                records.append({k: cached[k] for k in ("slug", "side", "team", "qtype", "query", "since",
                                                        "until", "status", "retrieved_at")}
                               | {"n_posts": len(cached["posts"]), "path": path.name})
    return pd.DataFrame(records)


# ----------------------------------------------------------------------------- market
def market_minutes_trades_only(game, plays, trades):
    """Original minute construction (src/pmsocial/ingame.py) without the retired CLOB fallback."""
    start, end = window(game)
    grid = pd.date_range(start, end - MIN, freq="min")
    out = pd.DataFrame({"slug": game.slug, "minute": grid})
    tr = trades.sort_values("ts", kind="stable")
    g = tr.assign(minute=tr.ts.dt.floor("min"), w=tr["size"] * tr.price_home).groupby("minute")
    last = g.price_home.last().reindex(grid)
    out["p_last"] = last.to_numpy()
    out["p_vwap"] = (g.w.sum() / g["size"].sum()).reindex(grid).to_numpy()
    out["p_med5"] = g.price_home.apply(lambda s: float(np.median(s.to_numpy()[-5:]))).reindex(grid).to_numpy()
    out["price_observed"] = ~np.isnan(out.p_last)
    out["price_source"] = np.where(out.price_observed, "trades", "ffill")
    out["p_home"] = out.p_last.ffill()
    out["logit_p"] = logit(out.p_home)
    out["n_trades"] = g.size().reindex(grid).fillna(0).to_numpy()
    out["volume_usd"] = g.usd.sum().reindex(grid).fillna(0.0).to_numpy()
    out["flow_home"] = g.flow_home.sum().reindex(grid).fillna(0.0).to_numpy()
    out["buy_home_usd"] = g.flow_home.apply(lambda s: s[s > 0].sum()).reindex(grid).fillna(0.0).to_numpy()
    out["sell_home_usd"] = g.flow_home.apply(lambda s: -s[s < 0].sum()).reindex(grid).fillna(0.0).to_numpy()

    pl = plays.dropna(subset=["ts"]).sort_values("ts", kind="stable")
    pl = pl[(pl.ts >= start) & (pl.ts < end)]
    pm = pl.assign(minute=pl.ts.dt.floor("min")).groupby("minute")
    lastp = pm[["score_home", "score_away", "sec_remaining", "espn_wp_home"]].last().reindex(grid)
    for c, v in {"score_home": 0, "score_away": 0, "sec_remaining": 4 * 720, "espn_wp_home": np.nan}.items():
        out[c] = lastp[c].ffill().fillna(v).to_numpy()
    out["score_diff"] = out.score_home - out.score_away
    for side in ("home", "away"):
        pts = pl[pl.scoring_side == side].assign(minute=lambda d: d.ts.dt.floor("min"))
        out[f"pts_{side}"] = pts.groupby("minute").points.sum().reindex(grid).fillna(0).to_numpy()
    tip, final = pl.ts.min(), pl.ts.max()
    cutoff = out.minute + MIN
    out["in_game"] = (cutoff > tip) & (cutoff <= final)       # exact-boundary rule (final replication)
    ing = out[out.in_game]
    checks = {"slug": game.slug, "tip_utc": tip, "final_play_utc": final,
              "final_score": f"{int(pl.score_away.iloc[-1])}-{int(pl.score_home.iloc[-1])} (away-home)",
              "home_win": int(pl.score_home.iloc[-1] > pl.score_away.iloc[-1]),
              "n_plays": len(plays), "share_plays_with_wallclock": float(plays.ts.notna().mean()),
              "n_scoring_plays": int(pl.scoring_play.sum()),
              "plays_out_of_order": int((plays.dropna(subset=["ts"]).ts.diff().dt.total_seconds() < 0).sum()),
              "in_game_minutes": int(len(ing)),
              "in_game_price_observed_share": float(ing.price_observed.mean()) if len(ing) else 0.0,
              "n_trades_window": int(len(trades)), "n_trades_in_game": int(ing.n_trades.sum()),
              "volume_usd_in_game": float(ing.volume_usd.sum()),
              "final_price_home": float(out.loc[out.minute <= final, "p_home"].dropna().iloc[-1])
              if out.p_home.notna().any() else np.nan,
              "trades_wrong_market": int((trades.conditionId != game.condition_id).sum()),
              "trades_unknown_asset": int(trades.token_side.isna().sum())}
    return out, checks


def game_trades(game):
    start, end = window(game)
    tr = polymarket.fetch_trades(game.condition_id, start, end)
    if tr.empty:
        raise RuntimeError("no trades returned")
    tr = tr[tr.ts < end].copy()
    home = tr.asset == str(game.token_home)
    tr["token_side"] = np.where(home, "home", np.where(tr.asset == str(game.token_away), "away", None))
    tr["price"] = tr.price.astype(float)
    tr["size"] = tr["size"].astype(float)
    tr["price_home"] = np.where(home, tr.price, 1 - tr.price)
    tr["usd"] = tr["size"] * tr.price
    buys_home = (home & (tr.side == "BUY")) | (~home & (tr.side == "SELL"))
    tr["flow_home"] = np.where(buys_home, tr.usd, -tr.usd)
    tr.insert(0, "slug", game.slug)
    return tr[["slug", "ts", "token_side", "side", "size", "price", "price_home", "usd", "flow_home",
               "conditionId", "asset", "transactionHash"]].reset_index(drop=True)


def reference_prices(game):
    """data-api v2 prices-history, 300 s buckets (finest available for closed markets). Reference only."""
    path = RAW / "polymarket_v2_prices" / f"{game.slug}.json"
    if path.exists():
        res = json.loads(path.read_text())
    else:
        start, end = window(game)
        res = apilog.get(f"{DATA_API}/v2/prices-history", {"token_id": str(game.token_home),
                         "start": int(start.timestamp()), "end": int(end.timestamp()), "bucket_seconds": 300},
                         source="polymarket_v2_prices", min_interval=.25,
                         count_fn=lambda r: len(r.get("data", [])))
        if res is None:
            return pd.DataFrame(columns=["slug", "ts", "p_ref_home"])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(res))
    d = pd.DataFrame(res.get("data", []))
    if d.empty:
        return pd.DataFrame(columns=["slug", "ts", "p_ref_home"])
    return pd.DataFrame({"slug": game.slug, "ts": pd.to_datetime(d.timestamp, unit="s", utc=True),
                         "p_ref_home": d.price.astype(float), "resolution_s": d.resolution_seconds})


# ----------------------------------------------------------------------------- per game
def collect_one(game, cfg):
    d = PER_GAME / game.slug
    status_path = d / "status.json"
    if status_path.exists() and json.loads(status_path.read_text()).get("complete"):
        return json.loads(status_path.read_text())
    d.mkdir(parents=True, exist_ok=True)
    st = {"slug": game.slug, "game_date_local": game.game_date_local, "complete": False}
    try:
        start, end = window(game)
        try:
            plays = espn.plays_table(game)
        except (LookupError, RuntimeError, KeyError) as e:
            st.update(stage="espn", reason=repr(e)[:300]); raise
        st["espn_ok"] = True
        ts = plays.ts.dropna()
        st["espn_inside_window"] = bool(len(ts) and ts.min() >= start and ts.max() < end)
        try:
            tr = game_trades(game)
        except (RuntimeError, KeyError) as e:
            st.update(stage="trades", reason=repr(e)[:300]); raise
        market, checks = market_minutes_trades_only(game, plays, tr)
        st.update(checks)
        ref = reference_prices(game)
        bs = collect_bluesky(game, cfg)
        st["bsky_windows"] = int(len(bs))
        st["bsky_failed_windows"] = int((bs.status == "failed").sum())
        st["bsky_truncated_windows"] = int((bs.status == "truncated").sum())
        plays.to_parquet(d / "plays.parquet", index=False)
        tr.to_parquet(d / "trades.parquet", index=False)
        market.to_parquet(d / "market_minute.parquet", index=False)
        ref.to_parquet(d / "ref_prices.parquet", index=False)
        bs.to_csv(d / "bsky_windows.csv", index=False)
        st["complete"] = True
    except Exception as e:  # noqa: BLE001 - every failure is recorded, never silently dropped
        st.setdefault("stage", "unknown")
        st.setdefault("reason", repr(e)[:300])
        st["traceback"] = traceback.format_exc()[-800:]
    status_path.write_text(json.dumps(st, default=str, indent=1))
    return st


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--slugs", nargs="*", default=None)
    args = ap.parse_args()
    cfg = json.loads(CONFIG.read_text())
    RAW.mkdir(parents=True, exist_ok=True)
    PER_GAME.mkdir(parents=True, exist_ok=True)
    apilog.LOGS = RAW / "request_logs"
    polymarket.RAW, espn.RAW = RAW / "polymarket", RAW / "espn"
    seed_caches()
    lo, hi = cfg["universe"]["local_dates_inclusive"]
    cand = polymarket.candidate_table(discover(lo, hi))
    cand = cand[cand.game_date_local.between(lo, hi)].drop_duplicates("slug").sort_values(["game_start_utc", "slug"])
    cand.to_csv(OUT / "candidate_games.csv", index=False)
    valid = cand[cand.exclusion.isna()].copy()
    if args.slugs:
        valid = valid[valid.slug.isin(args.slugs)]
    if args.limit:
        valid = valid.head(args.limit)
    print(f"CANDIDATES {len(cand)} valid-market {len(valid)} dates {valid.game_date_local.nunique()}", flush=True)
    results = []
    with ThreadPoolExecutor(args.workers) as ex:
        futs = {ex.submit(collect_one, g, cfg): g.slug for _, g in valid.iterrows()}
        for i, f in enumerate(as_completed(futs), 1):
            st = f.result()
            results.append(st)
            print(f"[{i}/{len(futs)}] {st['slug']} complete={st.get('complete')} "
                  f"{st.get('stage', '')} {str(st.get('reason', ''))[:120]}", flush=True)
    pd.DataFrame(results).drop(columns=["traceback"], errors="ignore").to_csv(OUT / "collection_status.csv", index=False)
    print("DONE", sum(r.get("complete", False) for r in results), "of", len(results), flush=True)


if __name__ == "__main__":
    main()
