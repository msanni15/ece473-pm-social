"""Data assembly for Phase 1: original and corrected versions of the same games.

market variants
    original     processed minute files of the original study (last trade, CLOB fallback)
    trades_only  last trade only (no CLOB), plus VWAP and median-of-last-5 alternatives
social variants
    timing:  'sort_at' (original: min(created, indexed)) or 'observable_at' (max)
    queries: 'original' (one canonical query per team) or 'std' (standardized
             Q_full/Q_nick/Q_alias + uniform relevance rule)
"""
from __future__ import annotations

import glob
import json
import re
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

import rx_common as rx
from rx_relevance import passes_context

EXP = rx.EXT / "data/processed/expanded"
RAW_STD = rx.EXT / "data/raw/expanded/bluesky"
INJURY = re.compile(r"injur|hurt|ankle|knee|locker room|ruled out|questionable|limp", re.I)
TRADES = {"pilot": rx.P / "ingame_trades.parquet", "oct24": rx.P / "final_social/trades.parquet",
          "nov34": rx.P / "final_replication/trades.parquet"}
ORIGINAL = ["pilot", "oct24", "nov34"]


def original_games() -> pd.DataFrame:
    return pd.concat([rx.games(c) for c in ORIGINAL], ignore_index=True)


# ----------------------------------------------------------------------------- market
def market_original(cohorts=ORIGINAL) -> pd.DataFrame:
    return pd.concat([rx.market_panel(c) for c in cohorts], ignore_index=True)


def minute_prices_from_trades(trades: pd.DataFrame, grid: pd.DataFrame) -> pd.DataFrame:
    """Trade-only prices on an existing (slug, minute) grid. No look-ahead: minute t uses trades in t."""
    t = trades.copy()
    t["ts"] = rx.utc(t.ts)
    t = t.sort_values(["slug", "ts"], kind="stable")
    t["minute"] = t.ts.dt.floor("min")
    t["w"] = t["size"] * t.price_home
    g = t.groupby(["slug", "minute"])
    agg = pd.DataFrame({"p_last": g.price_home.last(),
                        "p_vwap": g.w.sum() / g["size"].sum(),
                        "p_med5": g.price_home.apply(lambda s: float(np.median(s.to_numpy()[-5:])))}).reset_index()
    out = grid.merge(agg, on=["slug", "minute"], how="left", validate="one_to_one")
    out = out.sort_values(["slug", "minute"])
    out["price_observed_trades"] = out.p_last.notna()
    for c in ("p_last", "p_vwap", "p_med5"):
        out[c] = out.groupby("slug")[c].ffill()
    return out


def market_trades_only(cohorts=ORIGINAL) -> pd.DataFrame:
    """Original market grid with p_home replaced by the trade-only last price (CLOB fallback removed)."""
    m = market_original(cohorts).rename(columns={"p_vwap": "p_vwap_original_ffill", "p_clob": "p_clob_original"})
    trades = pd.concat([pd.read_parquet(TRADES[c]) for c in cohorts], ignore_index=True)
    prices = minute_prices_from_trades(trades[trades.slug.isin(m.slug)], m[["slug", "minute"]])
    m = m.merge(prices, on=["slug", "minute"], how="left", validate="one_to_one")
    m["p_home_original"] = m.p_home
    m["p_home"] = m.p_last
    m["price_observed"] = m.price_observed_trades
    return m


# ----------------------------------------------------------------------------- social
def social_minutes(posts: pd.DataFrame, market: pd.DataFrame, timing: str,
                   coverage: pd.DataFrame) -> pd.DataFrame:
    """Original Bluesky minute features from a post table.

    posts: slug, side, uri, <timing>, kw_injury. coverage: slug, minute, bsky_ok.
    abn_* = log1p(count) - mean log1p(count) over the 120 minutes before scheduled tip
    (NaN unless all 120 are covered), as in the original study.
    """
    grid = market[["slug", "minute", "game_start_utc"]].drop_duplicates(["slug", "minute"])
    grid = grid.merge(coverage, on=["slug", "minute"], how="left")
    grid["bsky_ok"] = grid.bsky_ok.fillna(False).astype(bool)
    p = posts.copy()
    p["minute"] = p[timing].dt.floor("min")
    frames = []
    for side in ("home", "away"):
        s = p[p.side == side].groupby(["slug", "minute"]).agg(n=("uri", "size"), inj=("kw_injury", "sum"))
        s.columns = [f"posts_{side}", f"injury_{side}"]
        frames.append(s)
    counts = pd.concat(frames, axis=1).reset_index()
    out = grid.merge(counts, on=["slug", "minute"], how="left")
    for c in ("posts_home", "posts_away", "injury_home", "injury_away"):
        out[c] = out[c].fillna(0.0).astype(float)
        out.loc[~out.bsky_ok, c] = np.nan
    for side in ("home", "away"):
        pre = out[out.minute < out.game_start_utc]
        stats = pre.groupby("slug")[f"posts_{side}"].agg(lambda s: np.log1p(s).mean() if (len(s) == 120 and s.notna().all()) else np.nan)
        out[f"abn_{side}"] = np.log1p(out[f"posts_{side}"]) - out.slug.map(stats)
    out["imbalance"] = np.log1p(out.posts_home) - np.log1p(out.posts_away)
    return out[["slug", "minute", "posts_home", "posts_away", "abn_home", "abn_away", "imbalance",
                "injury_home", "injury_away", "bsky_ok"]]


def original_posts(cohorts=ORIGINAL) -> pd.DataFrame:
    return pd.concat([rx.posts(c) for c in cohorts], ignore_index=True)


def original_coverage(market: pd.DataFrame) -> pd.DataFrame:
    return market[["slug", "minute", "bsky_ok"]]


# ----------------------------------------------------------------------------- standardized posts
def _parse_post(p: dict) -> dict:
    rec, au = p.get("record", {}), p.get("author", {})
    embed = rec.get("embed") or {}
    etype = embed.get("$type", "")
    reply = rec.get("reply") or {}
    quoted = (embed.get("record") or {}).get("uri") or ((embed.get("record") or {}).get("record") or {}).get("uri")
    ext = (embed.get("external") or {}).get("uri") or ""
    tags, mentions, links = [], [], []
    for f in rec.get("facets") or []:
        for feat in f.get("features", []):
            t = feat.get("$type", "")
            if t.endswith("#tag"):
                tags.append(feat.get("tag", ""))
            elif t.endswith("#mention"):
                mentions.append(feat.get("did", ""))
            elif t.endswith("#link"):
                links.append(feat.get("uri", ""))
    link = ext or (links[0] if links else "")
    domain = re.sub(r"^www\.", "", re.sub(r"^https?://([^/]+).*$", r"\1", link)) if link else ""
    return {"uri": p["uri"], "cid": p.get("cid"), "text": rec.get("text", ""),
            "created_at": rec.get("createdAt"), "indexed_at": p.get("indexedAt"),
            "author_did": au.get("did"), "handle": (au.get("handle") or "").lower(),
            "display_name": au.get("displayName") or "", "author_created_at": au.get("createdAt"),
            "is_reply": bool(reply), "reply_parent_uri": (reply.get("parent") or {}).get("uri"),
            "reply_root_uri": (reply.get("root") or {}).get("uri"),
            "is_quote": "record" in etype, "quoted_uri": quoted, "embed_type": etype,
            "has_link": bool(link), "link_domain": domain,
            "has_media": ("images" in etype) or ("video" in etype),
            "langs": ",".join(rec.get("langs") or []), "hashtags": ",".join(tags),
            "mention_dids": ",".join(mentions),
            # As of retrieval (days/weeks after the game): retrospective only, never a predictor.
            "retro_like_count": p.get("likeCount", 0), "retro_repost_count": p.get("repostCount", 0),
            "retro_reply_count": p.get("replyCount", 0), "retro_quote_count": p.get("quoteCount", 0)}


def std_windows(slug: str) -> list[dict]:
    return [json.loads(Path(f).read_text()) for f in sorted(glob.glob(str(RAW_STD / f"{slug}_*.json")))]


def std_posts_game(slug: str, home: str, away: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Deduplicated post-level table and per-window status for one game (std queries)."""
    rows, wins = [], []
    for w in std_windows(slug):
        wins.append({k: w[k] for k in ("slug", "side", "team", "qtype", "query", "since", "until", "status")}
                    | {"n": len(w["posts"])})
        if w["status"] == "failed":
            continue
        for p in w["posts"]:
            rows.append({"slug": slug, "side": w["side"], "team": w["team"], "qtype": w["qtype"],
                         "query": w["query"], "retrieved_at": w["retrieved_at"], **_parse_post(p)})
    wins = pd.DataFrame(wins)
    if not rows:
        return pd.DataFrame(), wins
    d = pd.DataFrame(rows)
    agg = d.groupby(["slug", "side", "uri"], sort=False).agg(
        qtypes=("qtype", lambda s: ";".join(sorted(set(s)))), queries=("query", lambda s: ";".join(sorted(set(s)))))
    d = d.drop_duplicates(["slug", "side", "uri"]).drop(columns=["qtype", "query"]).merge(
        agg.reset_index(), on=["slug", "side", "uri"])
    for c in ("created_at", "indexed_at", "author_created_at", "retrieved_at"):
        d[c] = rx.utc(d[c])
    d["observable_at"] = d[["created_at", "indexed_at"]].max(axis=1)
    d["sort_at"] = d[["created_at", "indexed_at"]].min(axis=1)
    d["opponent"] = np.where(d.side == "home", away, home)
    d["both_teams"] = d.duplicated("uri", keep=False)
    d["retained"] = [("Q_full" in q.split(";")) or passes_context(t, tm, op)
                     for q, t, tm, op in zip(d.qtypes, d.text, d.team, d.opponent)]
    d["kw_injury"] = d.text.fillna("").str.contains(INJURY)
    return d, wins


def std_coverage(wins: pd.DataFrame, grid: pd.DataFrame) -> pd.DataFrame:
    """Minute is covered when every std window of both sides containing it did not fail."""
    out = []
    for slug, gg in grid.groupby("slug"):
        w = wins[wins.slug == slug]
        ok = pd.Series(True, index=gg.minute.to_numpy())
        if w.empty:
            ok[:] = False
        for side in ("home", "away"):
            ws = w[w.side == side]
            covered = pd.Series(False, index=ok.index)
            failed = pd.Series(False, index=ok.index)
            for r in ws.itertuples():
                inside = (ok.index >= pd.Timestamp(r.since)) & (ok.index < pd.Timestamp(r.until))
                if r.status == "failed":
                    failed[inside] = True
                else:
                    covered[inside] = True
            ok &= covered & ~failed
        out.append(pd.DataFrame({"slug": slug, "minute": ok.index, "bsky_ok": ok.to_numpy()}))
    return pd.concat(out, ignore_index=True)


@lru_cache(maxsize=None)
def std_posts_for(slugs: tuple) -> tuple[pd.DataFrame, pd.DataFrame]:
    games = candidates().set_index("slug")
    ps, ws = [], []
    for s in slugs:
        p, w = std_posts_game(s, games.loc[s, "home"], games.loc[s, "away"])
        ps.append(p); ws.append(w)
    return pd.concat(ps, ignore_index=True), pd.concat(ws, ignore_index=True)


@lru_cache(maxsize=None)
def candidates() -> pd.DataFrame:
    c = pd.read_csv(EXP / "candidate_games.csv")
    c["game_start_utc"] = rx.utc(c.game_start_utc)
    return c
