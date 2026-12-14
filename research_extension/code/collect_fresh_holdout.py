"""Collect a NEW chronological holdout (games after the November replication).

Reuses the project's existing collectors (ESPN, Polymarket trades/prices, Bluesky
search) unchanged; only the date range, cache directories and output directory
differ. Does not fit or evaluate any model.

Run from the repository root:
    .venv/bin/python research_extension/code/collect_fresh_holdout.py
Reruns resume from successful caches.
"""
import gzip
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
import pandas as pd  # noqa: E402

from pmsocial import apilog, polymarket, espn, ingame, bluesky_ingame as social  # noqa: E402
from pmsocial.config import GAMMA_API  # noqa: E402

EXT = ROOT / "research_extension"
DESIGN = EXT / "register/fresh_holdout_design.json"
RAW = EXT / "data/raw/fresh_holdout"
OUT = EXT / "data/processed/fresh_holdout"


def discover(lo, hi):
    """Page through closed NBA events (newest first) and keep slugs dated lo..hi."""
    path = RAW / "gamma_events.json.gz"
    if path.exists():
        return json.loads(gzip.decompress(path.read_bytes()))
    result = []
    for offset in range(0, 20000, 100):
        page = apilog.get(f"{GAMMA_API}/events", {"tag_slug": "nba", "closed": "true", "limit": 100,
                                                "offset": offset, "order": "endDate", "ascending": "false"},
                          source="fresh_gamma", min_interval=.3, count_fn=len)
        if page is None:
            raise RuntimeError("Market discovery request failed")
        for event in page:
            match = polymarket.SLUG_RE.match(event.get("slug", ""))
            if match and lo <= match.group(3) <= hi:
                result.append(event)
        if not page or len(page) < 100 or min((e.get("endDate") or "9999") for e in page)[:10] < lo:
            break
    else:
        raise RuntimeError("Discovery pagination safety limit reached")
    path.write_bytes(gzip.compress(json.dumps(result).encode(), mtime=0))
    return result


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    design = json.loads(DESIGN.read_text())
    design_sha = hashlib.sha256(DESIGN.read_bytes()).hexdigest()
    apilog.LOGS = RAW / "request_logs"
    polymarket.RAW, espn.RAW = RAW / "polymarket", RAW / "espn"
    lo, hi = design["test_dates_inclusive"]
    candidates = polymarket.candidate_table(discover(lo, hi))
    candidates = candidates[candidates.game_date_local.between(lo, hi)]
    candidates = candidates.drop_duplicates("slug").sort_values(["game_start_utc", "slug"])
    valid = candidates.exclusion.isna()
    chosen = candidates[valid].groupby("game_date_local", sort=True).head(design["max_per_day"]).copy()
    chosen["selected"] = True
    candidates.to_csv(OUT / "candidate_games.csv", index=False)
    chosen.to_csv(OUT / "selected_games.csv", index=False)
    print(f"SELECTED {len(chosen)} games on {chosen.game_date_local.nunique()} dates", flush=True)
    markets, events, trades, windows, statuses, completed = [], [], [], [], [], []
    for _, game in chosen.iterrows():
        print("COLLECT", game.slug, flush=True)
        try:
            plays = espn.plays_table(game)
            start, end = social.game_window(game)
            if plays.ts.dropna().min() < start or plays.ts.dropna().max() >= end:
                raise ValueError("ESPN game extends outside fixed collection window")
            tr = ingame.game_trades(game)
            market, checks = ingame.market_minutes(game, plays, tr)
            if checks["trades_wrong_market"] or checks["trades_unknown_asset"]:
                raise ValueError("Trade identity check failed")
            w = social.collect_game(game, raw_dir=RAW / "bluesky")
            markets.append(market); events.append(plays); trades.append(tr); windows.extend(w)
            completed.append(game)
            statuses.append({"slug": game.slug, "status": "collected", "reason": "", **checks})
        except (RuntimeError, ValueError, KeyError, LookupError, IndexError) as exc:
            print("INCOMPLETE", game.slug, repr(exc), flush=True)
            statuses.append({"slug": game.slug, "status": "excluded_or_failed", "reason": repr(exc)})
        pd.DataFrame(statuses).to_csv(OUT / "collection_checks.csv", index=False)
    if not completed:
        raise RuntimeError("No complete games collected")
    games = pd.DataFrame(completed)
    posts = social.build_posts(windows, games)
    minutes = social.build_minutes(games, windows, posts)
    pd.concat(markets, ignore_index=True).to_parquet(OUT / "market_minute.parquet", index=False)
    pd.concat(events, ignore_index=True).to_parquet(OUT / "events.parquet", index=False)
    pd.concat(trades, ignore_index=True).to_parquet(OUT / "trades.parquet", index=False)
    posts.to_parquet(OUT / "bluesky_posts.parquet", index=False)
    minutes.to_parquet(OUT / "bluesky_minute.parquet", index=False)
    manifest = {"design_sha256": design_sha, "selected_games": len(chosen), "collected_games": len(games),
                "minute_rows": len(minutes), "post_side_rows": len(posts),
                "both_sides_covered_minutes": int(minutes.bsky_ok.sum()),
                "collected_at_utc": pd.Timestamp.now(tz="UTC").isoformat(),
                "status": "collection only; no model outcomes evaluated"}
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(json.dumps(manifest, indent=2), flush=True)


if __name__ == "__main__":
    main()
