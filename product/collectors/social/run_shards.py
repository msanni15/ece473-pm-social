"""Run from the repo root with python -m product.collectors.social.run_shards --help."""
import argparse
from collections import Counter, defaultdict
from datetime import timedelta
import gzip
import json
from pathlib import Path

import requests

from product import contract
from . import bluesky
from .common import (PublicClient, checkpoint, data_root, digest, iso, now, roster,
                     save, table_path, utc, window)

SEASONS = ("2025-26", "2024-25", "2026-27")


def records(path, table):
    return contract.read(path, table).fillna("").to_dict("records")


def annotate_month(root, season, month, current_path, posts):
    """Reconcile copies across sources, keeping each platform's export separate."""
    from product.social.dedup import annotate

    shards = {current_path: posts}
    for source in ("bluesky", "mastodon", "reddit"):
        path = table_path(root, "social_posts", source, season, month)
        if path != current_path and path.exists():
            shards[path] = records(path, "social_posts")
    rows = [p for shard in shards.values() for p in shard]
    # Previously exported excerpts may be truncated. Restore full text locally
    # for TF-IDF when the corresponding private checkpoints are available.
    missing = {p["text_sha256"] for p in rows if "_text" not in p and len(p["text_excerpt"]) == 280}
    restored = {}
    if missing:
        for source in {p["platform"] for p in rows}:
            for path in (root / "raw" / source / season / month).glob("*.json.gz"):
                with gzip.open(path, "rt", encoding="utf8") as f:
                    for p in json.load(f)["posts"]:
                        if p["text_sha256"] in missing:
                            restored[p["text_sha256"]] = p["_text"]
        for p in rows:
            if p["text_sha256"] in restored:
                p["_text"] = restored[p["text_sha256"]]
    annotate(rows)
    for path, shard in shards.items():
        save(path, "social_posts", shard)


def collect_query(source, get, run, platform, query, kind, start, end):
    try:
        posts, status = source.collect(get, query, start, end)
        retrieved = iso(now())
        for p in posts:
            p.update(retrieved_utc=retrieved, run_id=run, query=query, query_type=kind)
    except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError,
            OverflowError, RuntimeError) as exc:
        # A failed subdivision invalidates the parent count. Avoid logging bodies or URLs.
        print(platform, run, "failed", type(exc).__name__)
        posts, status = [], "failed"
    return {"window": window(run, platform, query, start, end, status, len(posts)), "posts": posts}


def social_shard(root, source, get, games, players, season, month):
    from product.social.match import Matcher

    platform = source.__name__.split(".")[-1]
    post_path = table_path(root, "social_posts", platform, season, month)
    window_path = table_path(root, "collection_windows", platform, season, month)
    windows = records(window_path, "collection_windows") if window_path.exists() else []
    initial = len(windows)
    if windows and not post_path.exists():
        raise ValueError("Restore the matching social_posts shard before resuming")
    previous = records(post_path, "social_posts") if post_path.exists() else []
    done = {(w["run_id"], w["query"], w["window_start_utc"]) for w in windows}
    by_key = {(p["post_id"], p["query"]): p for p in previous}
    for game in sorted(games, key=lambda g: utc(g["tipoff_utc"])):
        if getattr(get, "blocked", False) is True:
            break
        end = utc(game["tipoff_utc"])
        if end > now():
            continue
        start = end - timedelta(days=1)
        active = roster(game, players)
        matcher = Matcher(game, active)
        run = f"{platform}-{game['game_id']}"
        for query, kind in source.queries(game, active).items():
            if getattr(get, "blocked", False) is True:
                break
            if (run, query, iso(start)) in done:
                continue
            token = digest(f"{run}|{query}|{iso(start)}")
            cache = root / "raw" / platform / season / month / f"{token}.json.gz"
            data = checkpoint(cache, lambda: collect_query(
                source, get, run, platform, query, kind, start, end))
            windows.append(data["window"])
            done.add((run, query, iso(start)))
            for p in data["posts"]:
                matcher.label(p)
                key = p["post_id"], query
                if key not in by_key or (p["relevance_pass"] and
                                         str(by_key[key]["relevance_pass"]).lower() == "false"):
                    by_key[key] = p
    posts = list(by_key.values())
    if len(done) != len(windows):
        raise ValueError("Repeated collection window")
    if not window_path.exists() or len(windows) != initial:
        annotate_month(root, season, month, post_path, posts)
        save(window_path, "collection_windows", windows)
    if getattr(get, "blocked", False) is True:
        raise SystemExit("Service unavailable. The failed window was saved and collection stopped.")
    return len(posts), Counter(w["status"] for w in windows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True, help="Folder with games.csv and players.csv")
    parser.add_argument("--source", choices=["bluesky", "mastodon", "kalshi"], default="bluesky")
    parser.add_argument("--month", help="Only this local game month, YYYY-MM")
    args = parser.parse_args()
    games = records(args.reference / "games.csv", "games")
    players = records(args.reference / "players.csv", "players")
    grouped = defaultdict(list)
    for game in games:
        month = game["game_date_local"][:7]
        if game["season"] in SEASONS and (not args.month or args.month == month):
            grouped[game["season"], month].append(game)
    if not grouped:
        parser.error("No eligible season or month in reference")
    if args.source == "kalshi":
        from .kalshi import collect_prices
        return collect_prices(data_root(), grouped)
    if args.source == "mastodon":
        from . import mastodon as source
    else:
        source = bluesky
    get = PublicClient(source.SPACING)
    for season, month in sorted(grouped, key=lambda k: (SEASONS.index(k[0]), k[1])):
        count, states = social_shard(data_root(), source, get, grouped[season, month],
                                     players, season, month)
        print(args.source, season, month, "rows", count, dict(states))


if __name__ == "__main__":
    main()
