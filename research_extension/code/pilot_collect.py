"""Resumable collection. Cache only fields needed for the study, outside git."""

import gzip
import hashlib
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock, local

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data/misimi"
OUT = ROOT / "results/misimi"
for path in (CACHE, OUT):
    path.mkdir(parents=True, exist_ok=True)
SPEC = json.loads((ROOT / "register/misimi_pilot.json").read_text())["E6"]
START, SPLIT, END = (pd.Timestamp(SPEC[k]) for k in ("start", "split", "end"))
RACES = SPEC["queries"]
MARKETS = pd.read_csv(ROOT / "results/exp6_feasibility/eligible_political_markets.csv")
SEN = MARKETS[MARKETS.event_slug.str.endswith("-senate-election-winner") & MARKETS.eligible]
LOCK = Lock()
THREAD = local()
LAST = {}


def market(state):
    row = SEN[
        (SEN.event_slug == state.lower() + "-senate-election-winner")
        & SEN.group_item.str.endswith("(D)")
    ].iloc[0]
    assert row.outcomes == "Yes|No" and row.volume >= 500000
    return row


def request(url, params, delay=0.22):
    if not hasattr(THREAD, "session"):
        THREAD.session = requests.Session()
    for i in range(6):
        with LOCK:
            time.sleep(max(0, LAST.get(url, 0) + delay - time.monotonic()))
            LAST[url] = time.monotonic()
        try:
            r = THREAD.session.get(url, params=params, timeout=30)
            if r.status_code == 200:
                return r.json()
            print("HTTP", r.status_code, url, str(params)[:80], flush=True)
            if r.status_code not in (408, 429, 500, 502, 503, 504):
                r.raise_for_status()
            time.sleep(max(2**i, int(r.headers.get("Retry-After", 0))))
        except (requests.Timeout, requests.ConnectionError, ValueError) as e:
            print(type(e).__name__, url, flush=True)
            time.sleep(2**i)
    raise RuntimeError((url, str(params)[:90]))


def cached(path, get):
    path.parent.mkdir(exist_ok=True, parents=True)
    if path.exists():
        with gzip.open(path, "rt") as f:
            return json.load(f)
    result = get()
    tmp = path.with_suffix(".tmp")
    with gzip.open(tmp, "wt") as f:
        json.dump(result, f)
    tmp.replace(path)
    return result


def trades(state):
    m = market(state)
    cursor = None
    seen = set()
    rows = []
    for i in range(2000):
        params = {"condition_id": m.condition_id, "limit": 500}
        if cursor:
            params["cursor"] = cursor

        def fetch(params=params, cursor=cursor):
            j = request("https://data-api.polymarket.com/v2/trades", params)
            return {
                "data": [
                    {
                        k: t[k]
                        for k in (
                            "timestamp",
                            "token_id",
                            "outcome",
                            "condition_id",
                            "transaction_hash",
                            "price",
                            "size",
                            "side",
                        )
                    }
                    for t in j["data"]
                ],
                "pagination": j["pagination"],
                "cursor": cursor,
            }

        page = cached(CACHE / state / f"trades/{i}.json.gz", fetch)
        assert page["cursor"] == cursor
        data = page["data"]
        assert data and (not rows or data[0]["timestamp"] <= rows[-1]["timestamp"])
        rows.extend(data)
        if i % 25 == 0:
            print(state, i, pd.Timestamp(rows[-1]["timestamp"], unit="s", tz="UTC"), flush=True)
        if rows[-1]["timestamp"] < START.timestamp() or not page["pagination"]["has_more"]:
            break
        cursor = page["pagination"]["next_cursor"]
        assert cursor and cursor not in seen
        seen.add(cursor)
    else:
        raise RuntimeError("page limit")
    df = pd.DataFrame(rows)
    assert df.timestamp.is_monotonic_decreasing and df.timestamp.min() <= START.timestamp()
    assert df.condition_id.eq(m.condition_id).all()
    assert df.outcome.eq(df.token_id.map(dict(zip(json.loads(m.clob_token_ids), ["Yes", "No"])))).all()
    df = df.drop_duplicates(["transaction_hash", "token_id", "size", "price", "timestamp", "side"])
    df["ts"] = pd.to_datetime(df.timestamp, unit="s", utc=True)
    df = df[(df.ts >= START) & (df.ts < END)].iloc[::-1].copy()
    df.to_parquet(CACHE / state / "trades.parquet", index=False)
    print(state, "trades", len(df), flush=True)


def iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def search(state, q, a, b, audit=False):
    def fetch():
        j = request(
            "https://api.bsky.app/xrpc/app.bsky.feed.searchPosts",
            {"q": '"' + q + '"', "since": iso(a), "until": iso(b), "limit": 100, "sort": "latest"},
            0.32,
        )
        return [
            {
                "uri": p["uri"],
                "author": hashlib.sha256(p["author"]["did"].encode()).hexdigest(),
                "text": p["record"].get("text", ""),
                "created": p["record"].get("createdAt"),
                "indexed": p.get("indexedAt"),
                "links": [
                    f["uri"]
                    for facet in p["record"].get("facets", [])
                    for f in facet.get("features", [])
                    if "uri" in f
                ],
            }
            for p in j["posts"]
        ]

    page = cached(CACHE / state / f"posts/{q}/{int(a.timestamp())}_{int(b.timestamp())}.json.gz", fetch)
    if len(page) < (85 if audit and b - a > pd.Timedelta("1min") else 100):
        return page
    mid = (a + (b - a) / 2).floor("s")
    if mid <= a:
        raise RuntimeError("saturated second")
    return search(state, q, a, mid, audit) + search(state, q, mid, b, audit)


def posts(item):
    state, q, audit = item
    width = 3 if audit else 12
    rows = []
    for a in pd.date_range(START, END, freq=f"{width}h", inclusive="left"):
        rows.extend(search(state, q, a, a + pd.Timedelta(hours=width), audit))
        if a.hour == 0:
            print(q, a.date(), len(rows), flush=True)
    df = pd.DataFrame(rows, columns=["uri", "author", "text", "created", "indexed", "links"])
    df.drop_duplicates("uri").to_parquet(
        CACHE / state / (q + ("_audit" if audit else "") + ".parquet"), index=False
    )


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in {"trades", "posts", "audit"}:
        raise SystemExit("usage: pilot_collect.py {trades,posts,audit}")
    assert set(SEN.groupby("event_slug").volume.sum().nlargest(3).index) == {
        market(s).event_slug for s in RACES
    }
    fn, items = (
        (trades, list(RACES))
        if sys.argv[1] == "trades"
        else (
            posts,
            [(s, q, sys.argv[1] == "audit") for i in range(3) for s in RACES for q in [RACES[s][i]]],
        )
    )
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(fn, items))
