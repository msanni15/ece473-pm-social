"""Collect historical shards or refresh games within 24 hours of tipoff with --recent."""
import argparse
from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import timedelta
import gzip
import json
from pathlib import Path
import sys

import requests

if not __package__:
    # The scheduled workflow invokes this file directly from the repository.
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    __package__ = "product.collectors.social"

from . import bluesky
from .common import (PublicClient, checkpoint, data_root, digest, iso, load_pair,
                     log_failed_refresh, now, records, roster, save, table_path, utc, window)

SEASONS = ("2025-26", "2024-25", "2026-27")


def cache_name(run, query, start, preview_end=None):
    suffix = f"|{iso(preview_end)}" if preview_end else ""
    return digest(f"{run}|{query}|{iso(start)}{suffix}") + ".json.gz"


@contextmanager
def source_lock(root, name):
    """Serialize fetching and exporting for one service on macOS and Linux."""
    if sys.platform == "win32":
        # Prefetch is disabled on Windows. Leave the existing serial CLI available.
        yield
        return
    import fcntl
    path = root / "raw" / name / ".collector.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def saved_searches(posts, windows):
    """Validate restored results without counting the same post twice across games."""
    by_query = {}
    lower, upper, exported = Counter(), Counter(), Counter()
    for w in windows:
        query = w["query"]
        key = w["run_id"], query
        if key in by_query:
            raise ValueError("Repeated search for a game and query")
        start, end = utc(w["window_start_utc"]), utc(w["window_end_utc"])
        preview = w["run_id"].startswith(("bluesky-preview-", "mastodon-preview-"))
        duration = end - start
        if not (timedelta(0) < duration <= timedelta(hours=24)) or (
                not preview and duration != timedelta(hours=24)):
            raise ValueError("Unexpected pregame search duration")
        by_query[key] = (start, end, w["status"])
        if w["status"] != "failed":
            n = int(float(w["n_items"]))
            # Contract key (post_id, query) collapses overlapping game windows.
            lower[query] = max(lower[query], n)
            upper[query] += n
    for p in posts:
        key = p["run_id"], p["query"]
        if key not in by_query:
            raise ValueError("Post has no matching search window")
        start, end, status = by_query[key]
        if status == "failed" or not start <= utc(p["observable_utc"]) < end:
            raise ValueError("Post outside a successful search window")
        exported[p["query"]] += 1
    if any(not lower[q] <= exported[q] <= upper[q] for q in upper):
        raise ValueError("Post count disagrees with collection windows")


def annotate_month(root, season, month, current_path, posts):
    """Reconcile copies across the monitored sources, keeping each platform's export separate.
    Spec §4a: Mastodon is supplementary, outside repeat grouping, so it is annotated on its own and
    never rewrites the Bluesky or Reddit shards."""
    from product.social.dedup import annotate

    shards = {current_path: posts}
    monitored = ("bluesky", "reddit")
    peers = monitored if current_path.parent.parent.name in monitored else ()
    for source in peers:
        path = table_path(root, "social_posts", source, season, month)
        if path != current_path and path.exists():
            log = table_path(root, "collection_windows", source, season, month)
            other, windows = load_pair(path, "social_posts", log, source)
            if source != "reddit":
                saved_searches(other, windows)
            shards[path] = other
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


def prefetch_mastodon(root, get, games, season, month):
    """Fetch private checkpoints only. The regular pass labels and merges the posts."""
    from . import mastodon

    path = table_path(root, "collection_windows", "mastodon", season, month)
    done = set()
    if path.exists():
        done = {(w["run_id"], w["query"], utc(w["window_start_utc"]))
                for w in records(path, "collection_windows") if w["status"] != "failed"}
    states = Counter()
    cutoff = now()
    shared = {}
    last_tip = None
    for game in sorted(games, key=lambda g: utc(g["tipoff_utc"])):
        end = utc(game["tipoff_utc"])
        if end > cutoff:
            continue
        if end != last_tip:
            shared.clear()
            last_tip = end
        start = end - timedelta(days=1)
        run = f"mastodon-{game['game_id']}"
        for query, kind in mastodon.queries(game, []).items():
            if (run, query, start) in done:
                continue
            cache = root / "raw" / "mastodon" / season / month / cache_name(run, query, start)

            def fetch():
                # Simultaneous games share exactly the same public #nba timeline.
                if query in shared:
                    data = shared[query]
                    return {"window": dict(data["window"], run_id=run),
                            "posts": [dict(p, run_id=run) for p in data["posts"]]}
                return collect_query(mastodon, get, run, "mastodon", query, kind, start, end)

            data = checkpoint(cache, fetch)
            status = data["window"]["status"]
            if status != "failed":
                shared[query] = data
            states[status] += 1
            if getattr(get, "blocked", False) is True:
                raise SystemExit("Mastodon unavailable. Saved checkpoints and stopped.")
    return states


def social_shard(root, source, get, games, players, season, month, *, as_of=None):
    from product.social.match import Matcher

    platform = source.__name__.split(".")[-1]
    post_path = table_path(root, "social_posts", platform, season, month)
    window_path = table_path(root, "collection_windows", platform, season, month)
    previous, windows = load_pair(post_path, "social_posts", window_path, platform)
    saved_searches(previous, windows)
    # Retry failed tipoff windows. Their row is replaced by the new attempt.
    retry = [w for w in windows if w["status"] == "failed"
             and not w["run_id"].startswith(f"{platform}-preview-")]
    windows = [w for w in windows if w not in retry]
    changed = bool(retry)
    done = {(w["run_id"], w["query"], iso(w["window_start_utc"])) for w in windows}
    saved_ends = {w["run_id"]: utc(w["window_end_utc"]) for w in windows}
    by_key = {(p["post_id"], p["query"]): p for p in previous}
    previous_keys = defaultdict(list)
    for key, p in by_key.items():
        if p["run_id"].startswith(f"{platform}-preview-"):
            previous_keys[p["run_id"], p["query"]].append(key)
    cutoff = as_of or now()
    for game in sorted(games, key=lambda g: utc(g["tipoff_utc"])):
        if getattr(get, "blocked", False) is True:
            break
        tip = utc(game["tipoff_utc"])
        start = tip - timedelta(days=1)
        if start >= cutoff or (tip > cutoff and as_of is None):
            continue
        end = min(tip, cutoff)
        active = roster(game, players)
        matcher = Matcher(game, active)
        run = f"{platform}-{game['game_id']}"
        if run in saved_ends and saved_ends[run] != tip:
            raise ValueError(f"Tipoff changed for {run}. Rebuild in a separate data directory.")
        preview = f"{platform}-preview-{game['game_id']}"
        if end < tip:
            if run in saved_ends:
                continue
            run = preview
        # Re-search the full elapsed interval to catch late indexing. Only the
        # tipoff run is permanent. Replays of the same cutoff reuse checkpoints.
        prior = {w["query"]: w for w in windows if w["run_id"] == preview} if preview in saved_ends else {}
        replaced = set()
        for query, kind in source.queries(game, active).items():
            if getattr(get, "blocked", False) is True:
                break
            old = prior.get(query)
            if old and run == preview and utc(old["window_end_utc"]) >= end:
                continue
            if run != preview and (run, query, iso(start)) in done:
                continue
            token = cache_name(run, query, start, end if end < tip else None)
            cache = root / "raw" / platform / season / month / token
            data = checkpoint(cache, lambda: collect_query(
                source, get, run, platform, query, kind, start, end))
            if old:
                if old["status"] != "failed" and data["window"]["status"] == "failed":
                    log_failed_refresh(root, season, month, data["window"])
                    continue
                replaced.add((preview, query, old["window_end_utc"]))
                done.discard((preview, query, iso(old["window_start_utc"])))
                for key in previous_keys.get((preview, query), ()):
                    if key in by_key and by_key[key]["run_id"] == preview:
                        del by_key[key]
            windows.append(data["window"])
            changed = True
            done.add((run, query, iso(start)))
            for p in data["posts"]:
                matcher.label(p)
                key = p["post_id"], query
                if key not in by_key or (p["relevance_pass"] and
                                         str(by_key[key]["relevance_pass"]).lower() == "false"):
                    by_key[key] = p
        if replaced:
            windows = [w for w in windows
                       if (w["run_id"], w["query"], w["window_end_utc"]) not in replaced]
    posts = list(by_key.values())
    if len(done) != len(windows):
        raise ValueError("Repeated collection window")
    if not window_path.exists() or changed:
        saved_searches(posts, windows)
        annotate_month(root, season, month, post_path, posts)
        save(window_path, "collection_windows", windows)
    if getattr(get, "blocked", False) is True:
        raise SystemExit("Service unavailable. The failed window was saved and collection stopped.")
    return len(posts), Counter(w["status"] for w in windows)


def cached_status(path, platform, run, query, start, end):
    """Distinguish a complete private checkpoint from an unfinished export."""
    try:
        with gzip.open(path, "rt", encoding="utf8") as f:
            data = json.load(f)
        w = data["window"]
        rows = data["rows" if platform == "kalshi" else "posts"]
        if (w["platform"] != platform or w["run_id"] != run or w["query"] != query
                or utc(w["window_start_utc"]) != start or utc(w["window_end_utc"]) != end
                or not isinstance(rows, list)):
            return "invalid"
        if w["status"] == "failed":
            return "failed" if not rows and w["n_items"] == "" else "invalid"
        if w["status"] in ("ok", "truncated") and len(rows) == w["n_items"]:
            return w["status"]
    except (OSError, EOFError, KeyError, ValueError, TypeError, AttributeError):
        return "invalid"
    return "invalid"


def check_month(root, source, games, players, season, month, *, as_of=None):
    """Compare planned work with on-disk exports without making any API calls."""
    platform = source.__name__.split(".")[-1]
    table = "market_prices" if platform == "kalshi" else "social_posts"
    rows, windows = load_pair(table_path(root, table, platform, season, month), table,
                              table_path(root, "collection_windows", platform, season, month),
                              platform)
    if platform == "kalshi":
        source.saved_markets(rows, windows)
    else:
        saved_searches(rows, windows)
    saved = {(w["run_id"], w["query"], utc(w["window_start_utc"]), utc(w["window_end_utc"])): w
             for w in windows}
    summary = Counter(exported_rows=len(rows))
    cutoff = as_of or now()
    cache = root / "raw" / platform / season / month
    files = {p.name for p in cache.glob("*.json.gz")}
    for game in games:
        end = utc(game["tipoff_utc"])
        upcoming = end > cutoff
        if upcoming and as_of is None:
            summary["future_games"] += 1
            continue
        summary["games"] += 1
        if platform == "kalshi":
            start = end - timedelta(hours=48)
            queries = [source.event_id(game) + "-" + game[side].upper() for side in ("away", "home")]
        else:
            start = end - timedelta(hours=24)
            active = roster(game, players)
            teams = {p["team"] for p in active}
            summary["sides_without_rosters"] += 2 - len(teams)
            queries = source.queries(game, active)
        run = f"{platform}-{game['game_id']}"
        if upcoming:
            run = f"{platform}-preview-{game['game_id']}"
            summary["pregame"] += 1
        for query in queries:
            found = saved.pop((run, query, start, min(end, cutoff)), None)
            if found is None:
                # Preview files must never satisfy a full pregame search.
                if not upcoming and files:
                    name = (f"{query}-{int(end.timestamp())}.json.gz" if platform == "kalshi"
                            else cache_name(run, query, start))
                    if name in files:
                        state = cached_status(cache / name, platform, run, query, start, end)
                        summary[f"unexported_{state}"] += 1
                        continue
                # An absent market is not evidence of zero trades.
                summary["unverified_sides" if platform == "kalshi" else "pending"] += 1
            else:
                summary[found["status"]] += 1
    summary["outside_plan"] = len(saved)
    return dict(summary)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, default=data_root() / "reference",
                        help="Defaults to $COURTSIDE_DATA/reference")
    parser.add_argument("--source", choices=["bluesky", "mastodon", "kalshi"],
                        help="Defaults to Bluesky for backfills or all three sources with --recent")
    parser.add_argument("--recent", action="store_true",
                        help="Refresh the last and next 24 hours of tipoffs, including elapsed pregame time")
    parser.add_argument("--prefetch", action="store_true",
                        help="With --source mastodon, only cache historical searches for later export")
    parser.add_argument("--month", help="Only this local game month, YYYY-MM")
    parser.add_argument("--check", action="store_true",
                        help="Summarize coverage and missing windows offline without changing any files")
    args = parser.parse_args(argv)
    if args.prefetch and (args.source != "mastodon" or args.recent or args.check or sys.platform == "win32"):
        parser.error("--prefetch needs --source mastodon on macOS or Linux without --recent or --check")
    sources = [args.source] if args.source else (["bluesky", "mastodon", "kalshi"]
                                                if args.recent else ["bluesky"])
    as_of = now().replace(second=0, microsecond=0) if args.recent else None
    if not (args.reference / "games.csv").is_file():
        parser.error(f"Missing reference file {args.reference / 'games.csv'}")
    games = records(args.reference / "games.csv", "games")
    grouped = defaultdict(list)
    for game in games:
        if game["game_id"] != f"nba-{game['away']}-{game['home']}-{game['game_date_local']}":
            parser.error(f"Game ID conflicts with reference teams or date: {game['game_id']}")
        if as_of and abs(utc(game["tipoff_utc"]) - as_of) >= timedelta(hours=24):
            continue
        month = game["game_date_local"][:7]
        if game["season"] in SEASONS and (not args.month or args.month == month):
            grouped[game["season"], month].append(game)
    if not grouped:
        if args.recent:
            print("No games in the refresh window")
            return
        parser.error("No eligible season or month in reference")
    players = []
    if sources != ["kalshi"] and not args.prefetch:
        if not (args.reference / "players.csv").is_file():
            parser.error(f"Missing reference file {args.reference / 'players.csv'}")
        players = records(args.reference / "players.csv", "players")
    for name in sources:
        if args.check:
            run_source(name, grouped, players, True, as_of)
            continue
        with source_lock(data_root(), name):
            if args.prefetch:
                from . import mastodon
                get = mastodon.client()
                for season, month in sorted(grouped, key=lambda k: (SEASONS.index(k[0]), k[1])):
                    states = prefetch_mastodon(data_root(), get, grouped[season, month], season, month)
                    print("mastodon cached", season, month, dict(states), flush=True)
            else:
                run_source(name, grouped, players, False, as_of)


def run_source(name, grouped, players, check, as_of):
    if name == "kalshi":
        from product.collectors.market import kalshi as source
        if not check:
            return source.collect_prices(data_root(), grouped, as_of=as_of)
    elif name == "mastodon":
        from . import mastodon as source
    else:
        source = bluesky
    get = None
    if not check:
        get = source.client() if name == "mastodon" else PublicClient(source.SPACING)
    for season, month in sorted(grouped, key=lambda k: (SEASONS.index(k[0]), k[1])):
        if check:
            print(name, season, month, check_month(
                data_root(), source, grouped[season, month], players, season, month, as_of=as_of))
            continue
        count, states = social_shard(data_root(), source, get, grouped[season, month],
                                     players, season, month, as_of=as_of)
        print(name, season, month, "rows", count, dict(states))


if __name__ == "__main__":
    main()
