"""Historical Reddit submissions from the Arctic Shift archive.

Alicia approved archive use on Dec 17, 2026 (handoff T2: archives only with her written OK).
The live Reddit API cannot backfill (newest ~1,000 items per listing), so past seasons come
from https://arctic-shift.photon-reddit.com, a free research archive. Its guidance: a couple
of requests per second is fine, back off on HTTP 429.

Two stages:
  --fetch   one private checkpoint per (subreddit, UTC month): raw/reddit/<YYYY-MM>/<sub>.json.gz
  --export  offline: assign posts to pregame windows [tipoff - 24 h, tipoff), label with the
            frozen matcher and claim rules, write contract shards, reconcile duplicates.
"""
from argparse import ArgumentParser
from bisect import bisect_left
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import gzip
import json
import threading
import time

import requests

from .common import checkpoint, data_root, iso, now, records, roster, save, table_path, utc
from .reddit import SUBREDDITS, normalize_record

API = "https://arctic-shift.photon-reddit.com/api/posts/search"
# The archive rejects removed_by_category in `fields`, so full records are requested.
AGENT = "courtside-research/0.1 (Princeton ECE 473 course project; non-commercial)"
SPACING = 1.0          # seconds between request starts across all threads: at most 1 per second
EDIT_GRACE = 3600      # archived later than this, the body may be an edited version: keep the title only
SHARED = ("nba", "fantasybball", "sportsbook")
TEAM_SUBS = dict(zip(
    "atl bos bkn cha chi cle dal den det gsw hou ind lac lal mem mia mil min nop nyk okc orl phi "
    "phx por sac sas tor uta was".split(), SUBREDDITS[3:]))
CHUNK = {"nba": timedelta(days=1)}   # the busiest subreddit times out on wide ranges
DEFAULT_CHUNK = timedelta(days=31)   # a whole month: smaller subreddits fit in a few pages
MIN_CHUNK = timedelta(hours=2)


class ArchiveError(Exception):
    pass


class ArchiveClient:
    """Thread-safe pacing. 429 waits for the advertised reset; server timeouts are retried."""

    def __init__(self, spacing=SPACING):
        self.spacing = spacing
        self.lock = threading.Lock()
        self.next_at = 0.0
        self.session = requests.Session()
        self.session.headers["User-Agent"] = AGENT

    def _slot(self):
        with self.lock:
            wait = self.next_at - time.monotonic()
            self.next_at = max(self.next_at, time.monotonic()) + self.spacing
        if wait > 0:
            time.sleep(wait)

    def __call__(self, **params):
        for attempt in range(5):
            self._slot()
            try:
                r = self.session.get(API, params=params, timeout=(10, 90))
            except requests.RequestException as e:
                print("archive network", type(e).__name__, params.get("subreddit"), flush=True)
                time.sleep(5 * 2 ** attempt)
                continue
            if r.status_code != 200:
                print("archive", r.status_code, params.get("subreddit"), params.get("after"), r.text[:80], flush=True)
            if r.status_code == 429:
                reset = r.headers.get("X-RateLimit-Reset", "")
                wait = int(reset) + 1 if reset.isdigit() else 60
                with self.lock:
                    self.next_at = max(self.next_at, time.monotonic() + wait)
                continue
            if r.status_code in (422, 500, 502, 503, 504):
                # "Timeout. Maybe slow down a bit": pause every thread, then retry the same request.
                with self.lock:
                    self.next_at = max(self.next_at, time.monotonic() + 15 * (attempt + 1))
                continue
            r.raise_for_status()
            data = r.json().get("data")
            if data is None:
                raise ArchiveError(r.text[:200])
            return data
        raise ArchiveError("retries exhausted")


def to_row(item, run, retrieved):
    """Archive item -> social_posts row (unlabelled), or None if it can't be shown public."""
    created = int(item["created_utc"])
    late = int(item.get("retrieved_on") or created) - created > EDIT_GRACE
    record = dict(name="t3_" + item["id"], subreddit=item["subreddit"], title=item.get("title") or "",
                  selftext="" if late else (item.get("selftext") or ""), created_utc=created,
                  url=f"https://www.reddit.com/r/{item['subreddit']}/comments/{item['id']}/", author_id=item.get("author_fullname"),
                  removed_by_category=item.get("removed_by_category"))
    row = normalize_record(record)
    if row:
        row.update(retrieved_utc=retrieved, run_id=run)
    return row


def fetch_range(get, sub, start, end):
    """All submissions in [start, end) in ascending order, narrowing ranges the server can't finish."""
    items, after = {}, int(start.timestamp())
    stop = int(end.timestamp())
    while after < stop:
        page = get(subreddit=sub, after=after, before=stop, limit=100, sort="asc")
        fresh = [p for p in page if p["id"] not in items]
        for p in fresh:
            items[p["id"]] = p
        if len(page) < 100 or not fresh:
            break
        # Step back one second so posts sharing the boundary second are never skipped.
        after = max(after + 1, int(page[-1]["created_utc"]) - 1)
    return list(items.values())


def fetch_window(get, sub, start, end):
    run = "reddit-archive-" + start.strftime("%Y-%m")
    retrieved = iso(now())
    items, failed = {}, False
    cursor, step = start, CHUNK.get(sub, DEFAULT_CHUNK)
    while cursor < end:
        stop = min(cursor + step, end)
        try:
            for p in fetch_range(get, sub, cursor, stop):
                items[p["id"]] = p
            cursor = stop
            step = CHUNK.get(sub, DEFAULT_CHUNK)
        except (ArchiveError, requests.RequestException) as e:
            if step / 2 >= MIN_CHUNK:
                step = step / 2
                continue
            print("reddit", sub, start.date(), "failed", type(e).__name__, e, flush=True)
            failed = True
            break
    window = dict(run_id=run, platform="reddit", query=f"{sub}/new", window_start_utc=iso(start),
                  window_end_utc=iso(end), status="failed" if failed else "ok",
                  n_items="" if failed else len(items))
    posts = [] if failed else [r for r in (to_row(p, run, retrieved) for p in items.values()) if r]
    return dict(window=window, posts=posts)


def month_bounds(key):
    start = datetime.strptime(key, "%Y-%m").replace(tzinfo=timezone.utc)
    nxt = (start + timedelta(days=32)).replace(day=1)
    return start, nxt


def fetch_months(games):
    """UTC months touched by any elapsed pregame window, ordered as the caller listed the games."""
    out, cutoff = [], now()
    for g in games:
        tip = utc(g["tipoff_utc"])
        if tip > cutoff:
            continue
        for t in (tip - timedelta(days=1), tip):
            key = t.strftime("%Y-%m")
            if key not in out:
                out.append(key)
    return out


def fetch(root, get, months, workers=2):
    """Checkpoint every (subreddit, month). r/nba first: it carries most breaking news."""
    jobs = [(m, s) for m in months for s in SUBREDDITS]
    # Confirmatory months (2025-26 onward) before development months; r/nba first within each.
    jobs.sort(key=lambda j: (j[0] < "2025-08", j[1] != "nba", months.index(j[0])))

    def one(job):
        month, sub = job
        start, end = month_bounds(month)
        end = min(end, now())
        path = root / "raw" / "reddit" / month / f"{sub}.json.gz"
        data = checkpoint(path, lambda: fetch_window(get, sub, start, end))
        w = data["window"]
        print("reddit", month, sub, w["status"], w["n_items"], "kept", len(data["posts"]), flush=True)
        return w["status"]

    with ThreadPoolExecutor(workers) as pool:
        return Counter(pool.map(one, jobs))


def load_month(root, month):
    out = {}
    for path in sorted((root / "raw" / "reddit" / month).glob("*.json.gz")):
        with gzip.open(path, "rt", encoding="utf8") as f:
            out[path.name.removesuffix(".json.gz")] = json.load(f)
    return out


def export_month(root, games, players, season, month):
    """Label one season-month offline. Returns (rows, window statuses)."""
    from product.collectors.social.run_shards import annotate_month
    from product.social.match import Matcher

    cutoff = now()
    games = [g for g in games if utc(g["tipoff_utc"]) <= cutoff]
    windows, by_sub = {}, defaultdict(list)
    for key in fetch_months(games):
        for sub, data in load_month(root, key).items():
            w = data["window"]
            windows[w["run_id"], w["query"]] = w
            by_sub[sub].extend(data["posts"])
    if not windows:
        return 0, Counter()
    times = {}
    for sub, posts in by_sub.items():
        posts.sort(key=lambda p: p["observable_utc"])
        times[sub] = [utc(p["observable_utc"]) for p in posts]
    by_key = {}
    for game in sorted(games, key=lambda g: utc(g["tipoff_utc"])):
        tip = utc(game["tipoff_utc"])
        matcher = Matcher(game, roster(game, players))
        for sub in (*SHARED, TEAM_SUBS[game["away"]], TEAM_SUBS[game["home"]]):
            posts = by_sub.get(sub, [])
            lo, hi = bisect_left(times.get(sub, []), tip - timedelta(days=1)), bisect_left(times.get(sub, []), tip)
            for p in posts[lo:hi]:
                row = matcher.label(dict(p, query_type="subreddit_listing"))
                key = row["post_id"], row["query"]
                old = by_key.get(key)
                if old is None or (row["relevance_pass"] and not old["relevance_pass"]):
                    by_key[key] = row
    rows = list(by_key.values())
    post_path = table_path(root, "social_posts", "reddit", season, month)
    window_path = table_path(root, "collection_windows", "reddit", season, month)
    save(window_path, "collection_windows", list(windows.values()))
    annotate_month(root, season, month, post_path, rows)
    return len(rows), Counter(w["status"] for w in windows.values())


def main(argv=None):
    from .run_shards import SEASONS, source_lock

    ap = ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--export", action="store_true")
    ap.add_argument("--seasons", default="2025-26,2026-27,2024-25",
                    help="Comma-separated, in priority order")
    ap.add_argument("--workers", type=int, default=1)
    args = ap.parse_args(argv)
    root = data_root()
    seasons = args.seasons.split(",")
    assert all(s in SEASONS for s in seasons), seasons
    games = records(root / "reference" / "games.csv", "games")
    grouped = defaultdict(list)
    for g in games:
        if g["season"] in seasons:
            grouped[g["season"], g["game_date_local"][:7]].append(g)
    order = sorted(grouped, key=lambda k: (seasons.index(k[0]), k[1]))
    with source_lock(root, "reddit"):
        if args.fetch:
            months = fetch_months([g for k in order for g in grouped[k]])
            print("reddit fetch", dict(fetch(root, ArchiveClient(), months, args.workers)), flush=True)
        if args.export:
            players = records(root / "reference" / "players.csv", "players")
            for season, month in order:
                n, states = export_month(root, grouped[season, month], players, season, month)
                print("reddit", season, month, "rows", n, dict(states), flush=True)


if __name__ == "__main__":
    main()
