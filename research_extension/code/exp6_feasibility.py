"""Experiment 6 feasibility: political and cultural Polymarket markets (NO forecasting).

1. Discover closed events (Gamma) for political and cultural tags resolving 2026-10-01..2026-12-13.
2. Apply the frozen criteria (register/exp6_candidate_criteria.json) to individual binary markets.
3. Probe the top 5 eligible markets per category by listed volume:
   - most recent page of trades (data-api v2) -> trade timestamps/density near resolution
   - v2 price history at 3600 s (full life) and 300 s (final 3 days) -> availability
   - Bluesky page-1 counts for the market's primary query in 3 sampled hours
Outputs in research_extension/results/exp6_feasibility/.
"""
import gzip
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[2]
EXT = ROOT / "research_extension"
OUT = EXT / "results/exp6_feasibility"
RAW = EXT / "data/raw/exp6_feasibility"
OUT.mkdir(parents=True, exist_ok=True)
RAW.mkdir(parents=True, exist_ok=True)
GAMMA = "https://gamma-api.polymarket.com/events"
DATA = "https://data-api.polymarket.com"
BSKY = "https://api.bsky.app/xrpc/app.bsky.feed.searchPosts"
TAGS = {"political": ["politics", "elections", "midterms", "us-politics", "geopolitics", "world-elections"],
        "cultural": ["pop-culture", "culture", "awards", "movies", "music", "entertainment", "tv", "celebrities"]}
LO, HI = "2026-10-01", "2026-12-13"
S = requests.Session()
S.headers["User-Agent"] = "academic-research-client/0.1"
LOG = []


def get(url, params, pause=.3):
    for attempt in range(3):
        try:
            r = S.get(url, params=params, timeout=40)
            LOG.append({"url": url, "params": params, "status": r.status_code})
            time.sleep(pause)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (400, 403, 404, 410):
                return None
        except requests.RequestException as e:
            LOG.append({"url": url, "params": params, "status": repr(e)[:100]})
        time.sleep(2 * (attempt + 1))
    return None


def discover():
    path = RAW / "gamma_events.json.gz"
    if path.exists():
        return json.loads(gzip.decompress(path.read_bytes()))
    seen, events = set(), []
    for cat, tags in TAGS.items():
        for tag in tags:
            for off in range(0, 3000, 100):
                page = get(GAMMA, {"tag_slug": tag, "closed": "true", "limit": 100, "offset": off,
                                   "end_date_min": f"{LO}T00:00:00Z", "end_date_max": f"{HI}T23:59:59Z"})
                if not page:
                    break
                for e in page:
                    if e["id"] not in seen:
                        seen.add(e["id"])
                        events.append({**e, "_category": cat, "_tag": tag})
                if len(page) < 100:
                    break
    path.write_bytes(gzip.compress(json.dumps(events).encode(), mtime=0))
    return events


def query_for(market, event):
    """Primary Bluesky query: the outcome's own name in multi-outcome events, else the event subject."""
    git = (market.get("groupItemTitle") or "").strip()
    generic = {"yes", "no", "democrats", "republicans", "democratic", "republican", "other", ""}
    if git and git.lower() not in generic and not re.match(r"^[<>\d\s%$.,-]+", git):
        return f'"{git}"' if " " in git else git
    title = re.sub(r"\b(who will|which|will|win|the|be|by|in|of|on|election|winner|2026|\?)\b", " ", event.get("title", ""), flags=re.I)
    words = [w for w in re.findall(r"[A-Z][a-zA-Z.'-]+", title)]
    return f'"{" ".join(words[:3])}"' if len(words) >= 2 else (words[0] if words else "")


def markets_table(events):
    rows = []
    for e in events:
        for m in e.get("markets", []):
            try:
                outcomes = json.loads(m.get("outcomes") or "[]")
            except ValueError:
                outcomes = []
            end = (m.get("endDate") or e.get("endDate") or "")[:10]
            start = (m.get("startDate") or m.get("createdAt") or "")[:10]
            desc = (m.get("description") or e.get("description") or "")
            rows.append({"category": e["_category"], "tag": e["_tag"], "event_slug": e["slug"], "event_title": e.get("title"),
                         "market_id": m.get("id"), "question": m.get("question"), "group_item": m.get("groupItemTitle"),
                         "condition_id": m.get("conditionId"), "clob_token_ids": m.get("clobTokenIds"),
                         "outcomes": "|".join(outcomes), "volume": float(m.get("volume") or 0),
                         "start_date": start, "end_date": end, "closed": m.get("closed"),
                         "C1_resolved_window": bool(LO <= end <= HI) and bool(m.get("closed")),
                         "C2_binary": sorted(o.lower() for o in outcomes) == ["no", "yes"] or len(outcomes) == 2,
                         "C3_resolution": bool(re.search(r"resol|according to|official|source|certif|announc", desc, re.I)),
                         "C4_liquidity": float(m.get("volume") or 0) >= 500_000,
                         "C5_history": bool(start and end and (pd.Timestamp(end) - pd.Timestamp(start)).days >= 14),
                         "primary_query": query_for(m, e), "resolution_excerpt": desc[:240].replace("\n", " ")})
    t = pd.DataFrame(rows).drop_duplicates("market_id")
    t["C6_searchable"] = t.primary_query.str.len() > 2
    t["eligible"] = t[[c for c in t.columns if c.startswith("C") and c[1].isdigit()]].all(axis=1)
    return t


def probe(r):
    out = {"market_id": r.market_id}
    tokens = json.loads(r.clob_token_ids) if isinstance(r.clob_token_ids, str) else []
    tr = get(f"{DATA}/v2/trades", {"condition_id": r.condition_id, "limit": 500})
    data = (tr or {}).get("data", [])
    if data:
        ts = pd.to_datetime([d["timestamp"] for d in data], unit="s", utc=True)
        out.update(trades_api_ok=True, last500_span_hours=float((ts.max() - ts.min()).total_seconds() / 3600),
                   last500_trades_per_hour=500 / max((ts.max() - ts.min()).total_seconds() / 3600, 1e-6),
                   last_trade_utc=str(ts.max()), more_pages=bool((tr.get("pagination") or {}).get("has_more")))
    else:
        out.update(trades_api_ok=False)
    if tokens:
        end = pd.Timestamp(r.end_date, tz="UTC") + pd.Timedelta(days=1)
        h = get(f"{DATA}/v2/prices-history", {"token_id": tokens[0], "start": int((end - pd.Timedelta(days=60)).timestamp()),
                                             "end": int(end.timestamp()), "bucket_seconds": 3600})
        f = get(f"{DATA}/v2/prices-history", {"token_id": tokens[0], "start": int((end - pd.Timedelta(days=3)).timestamp()),
                                             "end": int(end.timestamp()), "bucket_seconds": 300})
        out.update(hourly_points_60d=len((h or {}).get("data", [])), five_min_points_final_3d=len((f or {}).get("data", [])))
    q = r.primary_query
    counts = []
    if q:
        end = pd.Timestamp(r.end_date, tz="UTC")
        for days_before in (14, 3, 0):
            s = (end - pd.Timedelta(days=days_before)).replace(hour=18)
            res = get(BSKY, {"q": q, "since": s.strftime("%Y-%m-%dT%H:%M:%SZ"),
                             "until": (s + pd.Timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                             "limit": 100, "sort": "latest"}, pause=.15)
            n = len((res or {}).get("posts", [])) if res is not None else None
            if n == 100:  # saturated page: estimate rate from a 5-minute window
                res5 = get(BSKY, {"q": q, "since": s.strftime("%Y-%m-%dT%H:%M:%SZ"),
                                  "until": (s + pd.Timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                                  "limit": 100, "sort": "latest"}, pause=.15)
                n5 = len((res5 or {}).get("posts", []))
                n = f">=100 (5-min window: {n5}{'+' if n5 == 100 else ''} -> ~{n5 * 12}/h)"
            counts.append(f"d-{days_before}:{n}")
    out["bluesky_posts_per_hour_samples"] = "; ".join(counts)
    return out


def main():
    ev = discover()
    t = markets_table(ev)
    t.to_csv(OUT / "candidate_markets_all.csv", index=False)
    el = t[t.eligible].sort_values("volume", ascending=False)
    summary = t.groupby("category").agg(events=("event_slug", "nunique"), markets=("market_id", "size"),
                                        C1=("C1_resolved_window", "sum"), C4_liquid=("C4_liquidity", "sum"),
                                        eligible=("eligible", "sum"), eligible_volume_usd=("volume", lambda v: float(v[t.loc[v.index, "eligible"]].sum())))
    top = pd.concat([el[el.category == c].drop_duplicates("event_slug").head(5) for c in ("political", "cultural")])
    probes = pd.DataFrame([probe(r) for r in top.itertuples()])
    top = top.merge(probes, on="market_id", how="left")
    top.to_csv(OUT / "probe_top5_per_category.csv", index=False)
    summary.to_csv(OUT / "category_summary.csv")
    pd.DataFrame(LOG).to_csv(OUT / "request_log.csv", index=False)
    print(summary.to_string())
    print(el.groupby("category").head(12)[["category", "event_title", "question", "group_item", "volume", "end_date", "primary_query"]].to_string(index=False))
    print(top[["category", "question", "volume", "end_date", "primary_query", "trades_api_ok", "last500_trades_per_hour",
               "hourly_points_60d", "five_min_points_final_3d", "bluesky_posts_per_hour_samples"]].to_string(index=False))


if __name__ == "__main__":
    main()
